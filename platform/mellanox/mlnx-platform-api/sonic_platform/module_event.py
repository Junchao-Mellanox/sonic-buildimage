#
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""Module change events: one poller for all modules, one observer per xcvrd task.

ModuleEventPoller runs independently of the xcvrd tasks:

1. apply ASIC readiness transitions (AsicEventMonitor),
2. register the module nodes of ready ASICs (ModuleNodeRegistry),
3. wait once for an ASIC or module notification,
4. turn the notifications, and the work due without one, into module
   events (ModuleModeHandler),
5. route the module events to port events (ModuleEventRouter) and publish them to the
   task that owns each port (ModuleEventObserver).

The poller knows no management mode and no port type. A management mode is a
ModuleModeHandler, a port type is a ModuleEventRouter rule, and a consumer is an
observer registered under an event key.
"""

import ctypes
import errno
import math
import os
import select
import struct
import threading
import time
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import wraps
from typing import Optional

from sonic_py_common.logger import Logger

from . import module_event_backend
from . import utils
from .device_data import DeviceDataManager
from .module_detection_flow import (
    ModuleDetectionFlow,
    EEPROM_READY_POLL_INTERVAL_SECONDS,
    EVENT_NOT_PRESENT,
    EVENT_POWER_BAD,
    EVENT_POWER_GOOD,
    EVENT_PRESENT,
    EVENT_RESET_DONE,
    STATE_FCP_NOT_PRESENT,
    STATE_FCP_PRESENT,
    STATE_FW_CONTROL,
    STATE_NOT_PRESENT,
    STATE_POWERED_ON,
    STATE_RESETTING,
)
from .module_sysfs import (
    ModuleSysfsMixin,
    SFP_STATUS_ERROR,
    SFP_STATUS_INSERTED,
    SFP_STATUS_REMOVED,
    SFP_STATUS_UNKNOWN,
    SFP_SYSFS_HW_PRESENT,
    SFP_SYSFS_INTERRUPT,
    SFP_SYSFS_POWER_GOOD,
    SFP_SYSFS_PRESENT,
    STARTUP_PRESENCE_CHANGED,
)

logger = Logger()

# Event keys. Each one names an observer and the keys of its event dict.
SFP_KEY = 'sfp'
CPO_KEY = 'elsfp'

ASIC_READY_DIR = '/var/run/hw-management/config'
# A poll wait is never longer than this, so that a shutdown is not held up
# and reset completions are seen in time.
MAX_POLL_WAIT_MS = 1000
POLLER_START_RETRY_SECS = 1
READ_ERROR_DELAY_SECS = 1
READ_ERROR_MIN_SLEEP_SECS = 0.5
EEPROM_READY_TIMEOUT_SECS = 2
# A port whose nodes are missing is retried after 1, 2, 4 ... seconds, up to this.
MAX_NODE_RETRY_DELAY_SECS = 32


@dataclass(frozen=True)
class NodeEvent:
    """Raw value read from a watched sysfs node.

    The mode handler interprets this value and can produce a ModuleEvent.
    """

    port: ModuleSysfsMixin
    node: str
    value: int
    first_poll: bool


@dataclass(frozen=True)
class ModuleEvent:
    """Decoded state change for the port that owns the module nodes.

    The router expands it into a PortEvent for each affected front-panel
    port. A status of None only schedules a refresh of the watched nodes.
    """

    port: ModuleSysfsMixin
    status: Optional[str]
    error: Optional[str]


@dataclass(frozen=True)
class PortEvent:
    """One physical module's status for all its front-panel indices."""

    indices: tuple
    status: str
    error: Optional[str]


@dataclass
class ModuleStatus:
    """A replacement must invalidate the old identity before reporting the new one."""

    latest: Optional[PortEvent] = None
    reported: Optional[PortEvent] = None
    removal_pending: bool = False


class ModuleEventObserver:
    """Keep one status per module, independent of the reader's speed."""

    def __init__(self, key):
        self.key = key
        self._condition = threading.Condition()
        self._modules = {}
        self._dirty = set()
        self._woken = False

    def publish(self, events):
        """Apply one poll cycle atomically. A module's banks always move together."""
        with self._condition:
            for event in events:
                indices = event.indices
                slot = self._modules.setdefault(indices, ModuleStatus())
                slot.latest = event
                # Unknown startup inventory may already be visible to xcvrd.
                if event.status == SFP_STATUS_REMOVED and (
                        slot.reported is None or slot.reported.status != SFP_STATUS_REMOVED):
                    slot.removal_pending = True
                if slot.removal_pending or slot.latest != slot.reported:
                    self._dirty.add(indices)
                else:
                    self._dirty.discard(indices)
            if self._dirty:
                self._condition.notify()

    def read_events(self, timeout_s=0):
        """Return all changed modules, at most one status per module per call."""
        with self._condition:
            if timeout_s > 0:
                self._condition.wait_for(lambda: self._dirty or self._woken, timeout_s)
            self._woken = False
            if not self._dirty:
                return None
            statuses, errors = {}, {}
            dirty, self._dirty = self._dirty, set()
            for indices in dirty:
                slot = self._modules[indices]
                if slot.removal_pending:
                    slot.reported = PortEvent(indices, SFP_STATUS_REMOVED, None)
                    slot.removal_pending = False
                    if slot.latest.status != SFP_STATUS_REMOVED:
                        self._dirty.add(indices)
                else:
                    slot.reported = slot.latest
                statuses.update(dict.fromkeys(indices, slot.reported.status))
                if slot.reported.error:
                    errors.update(dict.fromkeys(indices, slot.reported.error))
            return {self.key: statuses, f'{self.key}_error': errors}

    def wake(self):
        """Interrupt a wait on poller failure without overwriting module state."""
        with self._condition:
            self._woken = True
            self._condition.notify_all()


IN_MODIFY = 0x2
IN_CLOSE_WRITE = 0x8
IN_MOVED_FROM = 0x40
IN_MOVED_TO = 0x80
IN_CREATE = 0x100
IN_DELETE = 0x200
IN_IGNORED = 0x8000
_INOTIFY_EVENT = struct.Struct('iIII')


class _Inotify:
    """A non-blocking inotify descriptor."""

    def __init__(self):
        self._libc = ctypes.CDLL(None, use_errno=True)
        fd = self._libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if fd < 0:
            raise OSError(ctypes.get_errno(), 'inotify_init1 failed')
        self.fd = fd

    def add_watch(self, path, mask):
        """Returns: int, the watch descriptor"""
        wd = self._libc.inotify_add_watch(self.fd, os.fsencode(path), mask)
        if wd < 0:
            err = ctypes.get_errno()
            raise OSError(err, f'inotify_add_watch {path} failed')
        return wd

    def read_events(self):
        """Read the queued events without waiting.

        Returns:
            list: (wd, mask, name) tuples
        """
        events = []
        while True:
            try:
                data = os.read(self.fd, 65536)
            except BlockingIOError:
                return events
            if not data:
                return events
            offset = 0
            while offset < len(data):
                wd, mask, _, length = _INOTIFY_EVENT.unpack_from(data, offset)
                offset += _INOTIFY_EVENT.size
                name = data[offset:offset + length].rstrip(b'\0').decode(errors='replace')
                offset += length
                events.append((wd, mask, name))

    def close(self):
        os.close(self.fd)


class _DirWatch(_Inotify):
    """An inotify descriptor on one directory."""

    MASK = IN_MODIFY | IN_CLOSE_WRITE | IN_MOVED_FROM | IN_MOVED_TO | IN_CREATE | IN_DELETE

    def __init__(self, path):
        super().__init__()
        try:
            self.add_watch(path, self.MASK)
        except OSError:
            self.close()
            raise

    def drain(self):
        """Clear the wake-up records. The monitor reads readiness from files."""
        self.read_events()


class _SysfsPoll:
    """Wakes on POLLPRI, which sysfs_notify raises on a module node."""

    def __init__(self):
        self._poll = select.poll()

    def watch_readable_fd(self, fileno):
        self._poll.register(fileno, select.POLLIN)

    def register_module_node(self, fd):
        self._poll.register(fd, select.POLLERR | select.POLLPRI)

    def unregister(self, fd):
        self._poll.unregister(fd)

    def poll(self, timeout_ms):
        return [fileno for fileno, _ in self._poll.poll(timeout_ms)]

    def close(self):
        # select.poll keeps a registration table. The callers own the descriptors.
        self._poll = None


class AsicEventMonitor:
    """Readiness of each ASIC, from the HW-MGMT asicN_ready files.

    The directory watch wakes the poll when a file changes. Readiness is read
    again on every cycle, so a replaced file or a missed notification is still
    seen.
    """

    def __init__(self, asic_count, ready_dir=None):
        ready_dir = module_event_backend.path(ASIC_READY_DIR) if ready_dir is None else ready_dir
        self._ready_dir = ready_dir
        self._asic_count = asic_count
        # The watch starts before the first read, so no change falls between them.
        try:
            self._watch = _DirWatch(ready_dir)
        except OSError as e:
            logger.log_warning(f'Cannot watch {ready_dir}, ASIC readiness is read on every poll: {e}')
            self._watch = None
        self._asic_status = {}

    def fileno(self):
        return self._watch.fd if self._watch else None

    def is_ready(self, asic_index):
        """Return the latest tracked readiness for a 0-based ASIC index."""
        return self._asic_status.get(asic_index) is True

    def inherit_status(self, previous):
        """Preserve readiness through an incomplete sample during recovery."""
        self._asic_status.update(previous._asic_status)

    def read_transitions(self):
        """Report the ASICs whose readiness changed since the last call.

        An initial down sample invalidates inventory collected before polling.
        An initial up sample only establishes the baseline.

        Returns:
            list: (asic_index, ready) tuples
        """
        if self._watch:
            # Clear the queued wakeups so poll can sleep again. The file
            # contents below tell us the current readiness of each ASIC.
            self._watch.drain()
        transitions = []
        for asic_index in range(self._asic_count):
            path = os.path.join(self._ready_dir, f'asic{asic_index + 1}_ready')
            try:
                value = utils.read_int_from_file(path, raise_exception=True, log_func=None)
            except FileNotFoundError:
                value = 0
            except (OSError, ValueError):
                value = None
            if value not in (0, 1):
                # HW-MGMT can truncate the file before writing its value.
                # Keep the last known state until a valid sample arrives.
                self._asic_status.setdefault(asic_index, None)
                continue
            ready = value == 1
            # Start from the inventory assumption that an ASIC was up. A
            # truncated first read remains unknown until the first valid sample.
            last = self._asic_status.get(asic_index, True)
            self._asic_status[asic_index] = ready
            if last != ready:
                transitions.append((asic_index, ready))
        return transitions

    def close(self):
        if self._watch is not None:
            self._watch.close()
            self._watch = None


class ModuleNodeRegistry:
    """The open module nodes and the poll object that waits on them."""

    def __init__(self):
        self._poll = _SysfsPoll()
        self._nodes = {}            # fileno -> (port, fd, node)
        self._nodes_by_port = {}    # port -> {node: fileno}
        self._first_poll = set()    # filenos not polled yet
        self._pending = set()       # ports to register
        self._retry = {}            # port -> (retry time, backoff seconds)
        self._read_retries = {}     # fileno -> (retry time, backoff seconds)
        self._stale = {}            # (port, node) -> retry time for repeated ENODEV

    def watch_readable_fd(self, fileno):
        """Wake the poll on another readable descriptor, such as the ASIC watch."""
        self._poll.watch_readable_fd(fileno)

    def schedule_registration(self, ports):
        """Reconcile these ports at the next registration stage."""
        for port in ports:
            self._pending.add(port)
            self._retry.pop(port, None)

    def reconcile(self, can_register, handler):
        """Register the requested ports that can be polled.

        A port whose nodes are not all there yet is retried with a backoff.
        """
        now = time.monotonic()
        for port in list(self._pending):
            if not can_register(port):
                continue
            retry_at, backoff = self._retry.get(port, (0, 0))
            if now < retry_at:
                continue
            if self.refresh(port, handler):
                self._pending.discard(port)
                self._retry.pop(port, None)
            else:
                backoff = min(max(backoff * 2, 1), MAX_NODE_RETRY_DELAY_SECS)
                self._retry[port] = (now + backoff, backoff)

    def refresh(self, port, handler):
        """Make the registered nodes of a port match what the handler watches now.

        Returns:
            bool: True when no node needs a registration retry
        """
        current = self._nodes_by_port.get(port, {}).copy()
        complete = True
        added = []
        for node, required in handler.nodes_to_watch(port):
            if current.pop(node, None) is not None:
                continue
            if (port, node) in self._stale and time.monotonic() < self._stale[port, node]:
                complete = False
                continue
            try:
                fileno = self._register_node(port, node)
            except (OSError, ValueError) as error:
                logger.log_warning(f'Failed to register {node} for module {port.sdk_index}: {error!r}')
                complete = False
                continue
            if fileno is None:
                # A late CPO interrupt should be retried even if presence and
                # power are already being watched. Only CPO requests this node.
                if required or node == SFP_SYSFS_INTERRUPT:
                    complete = False
                continue
            added.append(fileno)
        for fileno in current.values():
            self._close(fileno)
        if added and not handler.on_registered(port):
            for fileno in added:
                self._close(fileno)
            return False
        return complete

    def _register_node(self, port, node):
        fd = port.get_fd(node)
        if fd is None:
            return None
        try:
            fileno = fd.fileno()
            self._poll.register_module_node(fd)
        except Exception:
            self._close_node_file(port, node, fd)
            raise
        self._nodes[fileno] = (port, fd, node)
        self._nodes_by_port.setdefault(port, {})[node] = fileno
        self._first_poll.add(fileno)
        return fileno

    def retire_interrupt(self, fileno):
        """Retry a stale optional interrupt without disturbing presence or power."""
        port = self._nodes[fileno][0]
        self._close(fileno)
        self.schedule_registration([port])

    def unregister(self, ports):
        """Close all nodes of these ports and forget any pending registration."""
        ports = set(ports)
        self._pending.difference_update(ports)
        for port in ports:
            for fileno in list(self._nodes_by_port.get(port, {}).values()):
                self._close(fileno)
            self._retry.pop(port, None)

    def close(self):
        for fileno in list(self._nodes):
            self._close(fileno)
        self._pending.clear()
        self._retry.clear()
        self._poll.close()

    def has_node(self, node):
        return any(n == node for _, _, n in self._nodes.values())

    def poll(self, timeout_ms):
        notified = self._poll.poll(timeout_ms)
        if not self._read_retries:
            return notified
        now = time.monotonic()
        due = (fileno for fileno, (retry_at, _) in self._read_retries.items() if retry_at <= now)
        return list(dict.fromkeys([*notified, *due]))

    def retry_read(self, fileno):
        """Reread a failed node even if its notification was already consumed."""
        now = time.monotonic()
        retry_at, delay = self._read_retries.get(fileno, (now, 0))
        if now >= retry_at:
            delay = min(max(delay * 2, 1), MAX_NODE_RETRY_DELAY_SECS)
            self._read_retries[fileno] = (now + delay, delay)

    def next_read_at(self):
        if self._read_retries:
            return min(retry_at for retry_at, _ in self._read_retries.values())
        return None

    def lookup(self, fileno):
        return self._nodes.get(fileno)

    def read(self, fileno):
        """Read and acknowledge one node.

        Returns:
            NodeEvent

        Raises:
            OSError, ValueError: the node cannot be read
        """
        port, fd, node = self._nodes[fileno]
        try:
            fd.seek(0)
            value = int(fd.read().strip())
        except OSError as error:
            if error.errno == errno.ENODEV:
                # A node may reopen successfully yet fail on every first read.
                key = (port, node)
                self._stale[key] = time.monotonic() + (1 if key in self._stale else 0)
            raise
        self._stale.pop((port, node), None)
        self._read_retries.pop(fileno, None)
        first_poll = fileno in self._first_poll
        self._first_poll.discard(fileno)
        return NodeEvent(port, node, value, first_poll)

    def _close(self, fileno):
        port, fd, node = self._nodes.pop(fileno)
        nodes = self._nodes_by_port[port]
        del nodes[node]
        if not nodes:
            del self._nodes_by_port[port]
        self._first_poll.discard(fileno)
        self._read_retries.pop(fileno, None)
        try:
            self._poll.unregister(fd)
        except KeyError:
            logger.log_debug(f'{node} for module {port.sdk_index} was already unregistered')
        except (ValueError, OSError) as error:
            logger.log_warning(f'Failed to unregister {node} for module {port.sdk_index}, fd {fileno}: {error!r}')
        self._close_node_file(port, node, fd)

    @staticmethod
    def _close_node_file(port, node, fd):
        try:
            fd.close()
        except OSError as error:
            logger.log_warning(f'Failed to close {node} for module {port.sdk_index}: {error!r}')


class ModuleModeHandler:
    """The contract of a module management mode.

    The handler owns all mode-specific module state, including the module
    readiness of each ASIC. The poller never changes that state itself.
    """

    def __init__(self, chassis):
        self._chassis = chassis
        self._deferred_inserts = set()
        self._ports_waiting_for_eeprom = {}  # port -> (next check, deadline)

    def prepare_modules(self):
        """Bring up what the mode needs before the poll, on every cycle.

        Returns:
            list: ModuleEvent, of the modules brought up by this call
        """
        return []

    def can_register(self, port):
        """Whether the port's module nodes can be registered now."""
        return True

    def nodes_to_watch(self, port):
        """The module nodes to poll for a port in its current state.

        Returns:
            list: (node, required) tuples
        """
        raise NotImplementedError

    def on_registered(self, port):
        """Return whether the new nodes are ready to poll. False retries registration."""
        return True

    def handle(self, notification):
        """Decode a node notification into module events.

        Returns:
            list: ModuleEvent
        """
        raise NotImplementedError

    def on_nodes_lost(self, ports):
        """Cancel stale work and recover only modules with invalid watches."""
        raise NotImplementedError

    def on_asic_down(self, asic_index, ports):
        """Stop the work on the modules of an ASIC that went down.

        Returns:
            list: ModuleEvent, the removal of every port
        """
        return [ModuleEvent(port, SFP_STATUS_REMOVED, None) for port in ports]

    def on_asic_up(self, asic_index, ports):
        """Start recovering the modules of an ASIC that came up."""

    def on_poller_restart(self, ready_ports):
        """Reconcile ports on ASICs that are currently ready."""

    def has_pending_work(self):
        return bool(self._deferred_inserts)

    def next_work_at(self):
        """Monotonic deadline for work that needs another read."""
        return None

    def _eeprom_ready(self, port):
        """Probe once. Subsequent checks run on the poller's deadlines."""
        if port in self._ports_waiting_for_eeprom:
            return False
        if port.is_eeprom_readable():
            return True
        now = time.monotonic()
        self._ports_waiting_for_eeprom[port] = (
            now + EEPROM_READY_POLL_INTERVAL_SECONDS, now + EEPROM_READY_TIMEOUT_SECS)
        return False

    def _finish_eeprom_ready_checks(self, skip_ports):
        module_events = []
        now = time.monotonic()
        for port, (next_check, deadline) in list(self._ports_waiting_for_eeprom.items()):
            if now < next_check or port in skip_ports:
                continue
            if not port.is_eeprom_readable():
                if deadline is not None and now < deadline:
                    self._ports_waiting_for_eeprom[port] = (
                        min(now + EEPROM_READY_POLL_INTERVAL_SECONDS, deadline), deadline)
                    continue
                if deadline is not None:
                    logger.log_error(f'SFP {port.sdk_index} eeprom is not ready')
                # For firmware-controlled modules xcvrd sees an unreadable
                # EEPROM as absence, so it will not retry the identity read.
                self._ports_waiting_for_eeprom[port] = (now + EEPROM_READY_TIMEOUT_SECS, None)
                continue
            del self._ports_waiting_for_eeprom[port]
            module_events.append(ModuleEvent(port, SFP_STATUS_INSERTED, None))
        return module_events

    def _take_deferred_inserts(self, removals_this_cycle):
        """Keep a reinsertion pending until the cycle after its removal."""
        ready = self._deferred_inserts.difference(removals_this_cycle)
        self._deferred_inserts.difference_update(ready)
        return ready

    def finish_pending_work(self, removals_this_cycle=frozenset()):
        """Work that is due without a notification, once per cycle after the poll.

        Returns:
            list: ModuleEvent
        """
        return []


class FirmwareMgmtHandler(ModuleModeHandler):
    """The driver brings modules up. Watch 'present' and report the driver's status."""

    def __init__(self, chassis):
        super().__init__(chassis)
        # The SDK notifies every node once when it is first polled. A status
        # equal to the one read at registration is that dummy event.
        self._status_before_first_poll = {}
        self._last_status = {}
        # Queue an event from the status read at registration after ASIC
        # recovery, after a change while unwatched, or when a startup read
        # disagrees with the reportable status.
        self._events_from_status_snapshot = []
        self._ports_to_report_at_registration = set()
        # Per port: next read time, backoff in seconds, and the last present
        # value. A deferred insertion has no node notification (None).
        self._status_read_retries = {}
        # Keep the startup readiness wait. During recovery the registry
        # retries each port independently so healthy ASICs keep polling.
        self._startup_wait_done = False

    def prepare_modules(self):
        if not self._startup_wait_done:
            self._startup_wait_done = True
            self._chassis.sfp_wait_ready_and_initialize_legacy()
        return []

    def nodes_to_watch(self, port):
        return [(SFP_SYSFS_PRESENT, True)]

    def _take_startup_presence(self, port):
        # Only bank zero owns the watch, but xcvrd reads every bank at startup.
        if not port.is_cpo() or getattr(port, 'bank_id', None) != 0:
            return port.take_startup_presence()
        observed = set()
        for index in port.get_port_indices():
            bank = self._chassis._get_port(index - 1)
            if bank is not None and bank.is_cpo() and bank.sdk_index == port.sdk_index:
                observed.add(bank.take_startup_presence())
        observed.discard(None)
        if len(observed) > 1:
            return STARTUP_PRESENCE_CHANGED
        return next(iter(observed), None)

    def on_registered(self, port):
        try:
            status = port.get_module_status()
        except (OSError, KeyError) as error:
            # The presence node can reappear before the driver can report
            # status. The registry retries this port with backoff.
            logger.log_warning(f'Cannot read initial status of module {port.sdk_index}: {error!r}')
            return False
        if status != SFP_STATUS_INSERTED:
            self._ports_waiting_for_eeprom.pop(port, None)
        report_snapshot = port in self._ports_to_report_at_registration
        if status == SFP_STATUS_UNKNOWN and report_snapshot:
            return False
        # The first SDK wakeup can repeat the registration status. Reconcile
        # both startup passes here so suppression cannot leave either table stale.
        startup_change = False
        if status != SFP_STATUS_UNKNOWN:
            startup_presence = self._take_startup_presence(port)
            startup_change = (
                startup_presence is STARTUP_PRESENCE_CHANGED
                or (startup_presence is False and status in (SFP_STATUS_INSERTED, SFP_STATUS_ERROR))
                or (startup_presence is True and status in (SFP_STATUS_REMOVED, SFP_STATUS_ERROR))
            )
        if status != SFP_STATUS_UNKNOWN and (
                startup_change or report_snapshot or self._last_status.get(port, status) != status):
            # Report the module once its nodes can be read, not when its
            # ASIC came up: they can appear later than the ASIC readiness.
            self._events_from_status_snapshot.extend(self._events_for_status(port, status))
        self._ports_to_report_at_registration.discard(port)
        self._status_before_first_poll[port] = status
        self._last_status[port] = status
        return True

    def handle(self, notification):
        port = notification.port
        status = self._read_status(port, notification.value)
        return [] if status is None else self._handle_status_change(port, status)

    def _read_status(self, port, presence=None):
        now = time.monotonic()
        retry_at, delay, pending_presence = self._status_read_retries.get(port, (0, 0, None))
        # Back off scheduled retries. A newly read node can signal a different state.
        if now < retry_at and presence is None:
            return None
        if presence is not None:
            pending_presence = presence
        try:
            status = port.get_module_status()
        except (OSError, KeyError) as error:
            if not delay:
                logger.log_warning(f'Cannot read status of module {port.sdk_index}: {error!r}')
            status = None
        # After ASIC recovery present can reach 1 before status leaves
        # unplugged. Updating status alone does not wake the present node.
        if status is None or (pending_presence == 1 and status in (SFP_STATUS_REMOVED, SFP_STATUS_UNKNOWN)):
            delay = min(max(delay * 2, 1), MAX_NODE_RETRY_DELAY_SECS)
            self._status_read_retries[port] = (now + delay, delay, pending_presence)
            # Report a real removal once, without repeating it on timer ticks.
            if presence is None and status == self._last_status.get(port):
                return None
            return status
        self._status_read_retries.pop(port, None)
        return status

    def _handle_status_change(self, port, status):
        last_status = self._last_status.get(port)
        if last_status == SFP_STATUS_UNKNOWN and status != SFP_STATUS_UNKNOWN:
            # This notification supplies the first reportable state after registration.
            self._take_startup_presence(port)

        if port in self._status_before_first_poll:
            if self._status_before_first_poll.pop(port) == status:
                logger.log_debug(f'Ignore dummy event {status} for SFP {port.sdk_index}')
                return []
        # The status read now is newer than one read when the nodes registered
        self._events_from_status_snapshot = [
            event for event in self._events_from_status_snapshot if event.port is not port
        ]
        # A new notification supersedes the deferred status read for this port.
        self._deferred_inserts.discard(port)
        if port in self._ports_waiting_for_eeprom:
            if status == SFP_STATUS_INSERTED:
                # Still waiting for the first insertion. Keep its deadline.
                return []
            del self._ports_waiting_for_eeprom[port]
        if status == SFP_STATUS_INSERTED and last_status == SFP_STATUS_INSERTED:
            # The SDK notifies the node only when it changes: the module went
            # out, or into an error, and came back before it was read.
            logger.log_notice(f'SFP {port.sdk_index} present changed but the status reads '
                              f'{status} again, handling it as removed and inserted')
            self._deferred_inserts.add(port)
            status = SFP_STATUS_REMOVED

        # Track the removal until reinsertion is delivered. If the module came
        # back between the present and status reads, its wakeup completes this
        # flap instead of starting a second one.
        self._last_status[port] = status
        logger.log_notice(f'Got SFP event: index={port.sdk_index}, value={status}')
        if status == SFP_STATUS_UNKNOWN:
            # A module inserted and removed before its event was read.
            logger.log_notice('unknown module state, maybe the port suffers two adjacent insertion/removal')
            return []
        return self._events_for_status(port, status)

    def has_pending_work(self):
        return bool(self._events_from_status_snapshot) or super().has_pending_work()

    def next_work_at(self):
        # A pending status read takes precedence over an older snapshot.
        deadlines = [entry[0] for entry in self._status_read_retries.values()]
        deadlines.extend(at for port, (at, _) in self._ports_waiting_for_eeprom.items()
                         if port not in self._status_read_retries)
        return min(deadlines, default=None)

    def finish_pending_work(self, removals_this_cycle=frozenset()):
        module_events, self._events_from_status_snapshot = self._events_from_status_snapshot, []
        now = time.monotonic()
        skip_ports = removals_this_cycle.union(self._status_read_retries)
        module_events.extend(self._finish_eeprom_ready_checks(skip_ports))
        # A fast unplug and replug can share one wakeup. Deliver removal
        # first, then reread status next cycle in case the module left again.
        pending = dict.fromkeys(self._take_deferred_inserts(removals_this_cycle))
        pending.update({port: presence
                        for port, (retry_at, _, presence) in self._status_read_retries.items()
                        if retry_at <= now and port not in removals_this_cycle})
        for port, presence in pending.items():
            status = self._read_status(port)
            if status is None:
                continue
            if presence is not None:
                module_events.extend(self._handle_status_change(port, status))
                continue
            self._last_status[port] = status
            if status not in (SFP_STATUS_UNKNOWN, SFP_STATUS_REMOVED):
                module_events.extend(self._events_for_status(port, status))
        return module_events

    def on_nodes_lost(self, ports):
        self._forget_ports(ports)
        self._ports_to_report_at_registration.update(ports)

    def _forget_ports(self, ports):
        for port in ports:
            self._deferred_inserts.discard(port)
            self._ports_to_report_at_registration.discard(port)
            self._status_before_first_poll.pop(port, None)
            self._last_status.pop(port, None)
            self._status_read_retries.pop(port, None)
            self._ports_waiting_for_eeprom.pop(port, None)
        self._events_from_status_snapshot = [
            event for event in self._events_from_status_snapshot if event.port not in ports
        ]

    def on_asic_down(self, asic_index, ports):
        self._forget_ports(ports)
        return super().on_asic_down(asic_index, ports)

    def on_asic_up(self, asic_index, ports):
        # Reported in on_registered()
        self._ports_to_report_at_registration.update(ports)

    def on_poller_restart(self, ready_ports):
        self._startup_wait_done = True
        self._ports_to_report_at_registration.update(ready_ports)

    def _events_for_status(self, port, status):
        # xcvrd skips inventory if get_presence() still sees an unreadable
        # EEPROM. Wait for it on every insertion, including a deferred replug.
        if status == SFP_STATUS_INSERTED and not self._eeprom_ready(port):
            return []
        error = None
        if status == SFP_STATUS_ERROR:
            status, error = port.get_error_info_from_sdk_error_type()
        return [ModuleEvent(port, status, error)]


def _defer_power_retries(method):
    """Let nested MDF transitions yield to this handler on a busy EEPROM."""
    @wraps(method)
    def run(handler, *args, **kwargs):
        token = ModuleDetectionFlow.power_retries.set(handler._power_retries)
        try:
            return method(handler, *args, **kwargs)
        finally:
            ModuleDetectionFlow.power_retries.reset(token)
    return run


class SoftwareMgmtHandler(ModuleModeHandler):
    """SONiC brings modules up. Run the MDF and report a module once it is stable."""

    def __init__(self, chassis, is_asic_ready_fn):
        super().__init__(chassis)
        self._initializer = chassis.module_host_mgmt_initializer
        self._is_asic_ready_fn = is_asic_ready_fn
        self._ports_to_resync = set()
        self._power_retries = {}  # port -> (next probe time, failed reads per offset)

    @_defer_power_retries
    def prepare_modules(self):
        ports = self._initializer.initialize(self._chassis, wait=False, is_asic_ready=self._is_asic_ready_fn)
        return [event for port in ports for event in self._get_stable_module_events(port)
                if event.status != SFP_STATUS_REMOVED]

    def can_register(self, port):
        # The nodes to watch depend on the state the initialization sets
        return self._initializer.can_register(port)

    def has_pending_work(self):
        return super().has_pending_work() or ModuleDetectionFlow.get_wait_ready_task().has_ready()

    def next_work_at(self):
        return min((entry[0] for pending in (self._ports_waiting_for_eeprom, self._power_retries)
                    for entry in pending.values()), default=None)

    def nodes_to_watch(self, port):
        required, optional = ModuleDetectionFlow.poll_types(port)
        return [(node, True) for node in required] + [(node, False) for node in optional]

    @_defer_power_retries
    def handle(self, notification):
        port = notification.port
        node = notification.node
        value = notification.value
        is_presence = node in (SFP_SYSFS_HW_PRESENT, SFP_SYSFS_PRESENT)
        if not is_presence and node != SFP_SYSFS_POWER_GOOD:
            logger.log_warning(f'Ignoring unexpected module node {node} for SFP {port.sdk_index}')
            return []
        resync = is_presence and port in self._ports_to_resync
        if resync:
            self._ports_to_resync.remove(port)
            if port.state == STATE_RESETTING and value == 1:
                # A reset completion may have been consumed by the old worker.
                wait_ready_task = ModuleDetectionFlow.get_wait_ready_task()
                wait_ready_task.cancel_wait(port.sdk_index)
                wait_ready_task.schedule_wait(port.sdk_index)
            elif (port.state != STATE_RESETTING and port not in self._power_retries
                  and not ModuleDetectionFlow.in_stable_state(port)):
                # Restart only if this worker has not already resumed detection.
                ModuleDetectionFlow.initialize_sfp_modules([port], wait=False)
                return self._get_stable_module_events(port)
        if ModuleDetectionFlow.is_dummy_event(port, node, value):
            if resync:
                # The first presence read matches MDF. Replay the status in
                # case the old worker died before it could deliver it.
                return self._get_stable_module_events(port)
            if notification.first_poll or not is_presence or value != 1 or port.state == STATE_RESETTING:
                # The SDK notifies every node once when it is first polled
                logger.log_debug(f'Ignore dummy event {node}:{value} for SFP {port.sdk_index}')
                return []
            if node == SFP_SYSFS_HW_PRESENT:
                # The node changed after its first poll and reads 1 again: the
                # module went out and came back before it was read.
                logger.log_notice(f'SFP {port.sdk_index} {node} changed but reads 1 again, '
                                  f'handling it as removed and inserted')
                self._deferred_inserts.add(port)
                value = 0
            # else: a firmware control module recovered from an error, which
            # the 'present' branch below reports as inserted

        logger.log_notice(f'Got SFP event: index={port.sdk_index}, type={node}, value={value}')
        self._power_retries.pop(port, None)
        if node == SFP_SYSFS_HW_PRESENT:
            if value == 1:
                port.processing_insert_event = True
            ModuleDetectionFlow.on_event(port, EVENT_PRESENT if value == 1 else EVENT_NOT_PRESENT)
        elif node == SFP_SYSFS_PRESENT:
            if str(value) == SFP_STATUS_ERROR:
                # An error can be the first sign of insertion. Report the error
                # alone, but advance FCP presence so a later unplug can clear it.
                if port.state == STATE_FCP_NOT_PRESENT:
                    ModuleDetectionFlow.on_event(port, EVENT_PRESENT)
                self._ports_waiting_for_eeprom.pop(port, None)
                status, error = port.get_error_info_from_sdk_error_type()
                return [ModuleEvent(port, status, error)]
            if str(value) == SFP_STATUS_INSERTED:
                # An always-firmware-controlled port also uses this node for
                # plug events. Advance its state so the next unplug is reported.
                if port.state == STATE_FCP_NOT_PRESENT:
                    ModuleDetectionFlow.on_event(port, EVENT_PRESENT)
            else:
                ModuleDetectionFlow.on_event(port, EVENT_NOT_PRESENT)
        elif node == SFP_SYSFS_POWER_GOOD:
            ModuleDetectionFlow.on_event(port, EVENT_POWER_GOOD if value == 1 else EVENT_POWER_BAD)
        return self._get_stable_module_events(port)

    @_defer_power_retries
    def finish_pending_work(self, removals_this_cycle=frozenset()):
        module_events = []
        for port in self._take_deferred_inserts(removals_this_cycle):
            if port.state not in (STATE_NOT_PRESENT, STATE_FCP_NOT_PRESENT) or not port.get_hw_present():
                continue
            port.processing_insert_event = True
            ModuleDetectionFlow.on_event(port, EVENT_PRESENT)
            module_events.extend(self._get_stable_module_events(port))

        ready_set = ModuleDetectionFlow.get_wait_ready_task().get_ready_set()
        if ready_set:
            ports = {port.sdk_index: port for port in self._chassis.get_sfp_list_for_polling()}
            for sdk_index in ready_set:
                port = ports.get(sdk_index)
                if port is None:
                    continue
                if not self._is_asic_ready_fn(port.get_asic_index()):
                    logger.log_info(f'SFP {sdk_index} ready event ignored: ASIC of the module is not ready')
                    continue
                ModuleDetectionFlow.on_event(port, EVENT_RESET_DONE)
                if ModuleDetectionFlow.in_stable_state(port):
                    module_events.extend(self._get_stable_module_events(port))
                elif port not in self._power_retries:
                    logger.log_error(f'SFP {sdk_index} failed to reach stable state, state={port.state}')
        module_events.extend(self._finish_power_checks(removals_this_cycle))
        module_events.extend(self._finish_eeprom_ready_checks(removals_this_cycle))
        return module_events

    def _finish_power_checks(self, removals_this_cycle):
        module_events = []
        now = time.monotonic()
        for port, (retry_at, _) in list(self._power_retries.items()):
            if port.state != STATE_POWERED_ON or not self._is_asic_ready_fn(port.get_asic_index()):
                self._power_retries.pop(port, None)
                continue
            if now < retry_at or port in removals_this_cycle or utils.get_shutdown_event().is_set():
                continue
            if port.get_hw_present():
                ModuleDetectionFlow.action_on_powered(port)
            else:
                self._power_retries.pop(port, None)
                ModuleDetectionFlow.on_event(port, EVENT_NOT_PRESENT)
            module_events.extend(self._get_stable_module_events(port))
        return module_events

    def on_nodes_lost(self, ports):
        self._cancel_work(ports)
        self._initializer.request_port_initialization(self._chassis, ports)

    def _cancel_work(self, ports):
        wait_ready_task = ModuleDetectionFlow.get_wait_ready_task()
        self._ports_to_resync.difference_update(ports)
        for port in ports:
            wait_ready_task.cancel_wait(port.sdk_index)
            self._power_retries.pop(port, None)
            self._deferred_inserts.discard(port)
            self._ports_waiting_for_eeprom.pop(port, None)

    def on_asic_down(self, asic_index, ports):
        self._cancel_work(ports)
        self._initializer.request_initialization(asic_index)
        return super().on_asic_down(asic_index, ports)

    def on_asic_up(self, asic_index, ports):
        # Prepare each module as its sysfs nodes return.
        self._initializer.request_initialization(asic_index)

    def on_poller_restart(self, ready_ports):
        self._ports_to_resync.update(ready_ports)

    def _get_stable_module_events(self, port):
        if not ModuleDetectionFlow.in_stable_state(port):
            self._ports_waiting_for_eeprom.pop(port, None)
            logger.log_debug(f'SFP {port.sdk_index} does not reach stable state, state={port.state}')
            return []
        status = port.get_change_event_status()
        if status != SFP_STATUS_INSERTED:
            self._ports_waiting_for_eeprom.pop(port, None)
        if not self._initializer.is_port_initialized(port):
            # Refresh the watches even while this module is hidden from xcvrd.
            return [ModuleEvent(port, None, None)]
        if (status == SFP_STATUS_INSERTED and port.state in (STATE_FW_CONTROL, STATE_FCP_PRESENT)
                and not self._eeprom_ready(port)):
            return [ModuleEvent(port, None, None)]
        return [ModuleEvent(port, status, None)]


class ModuleEventRouter:
    """Maps the port that owns a module to its front panel ports and their observer.

    The banks of an optical engine share one module: bank 0 owns its nodes,
    and its events go to every bank. CPO ports report to the CPO task, other
    ports to the SFP task.
    """

    def route(self, module_events):
        """Preserve intermediate removals and group banks before taking the reader lock."""
        payloads = {}
        for event in module_events:
            if event.status is None:
                continue
            key = CPO_KEY if event.port.is_cpo() else SFP_KEY
            indices = tuple(event.port.get_port_indices())
            payloads.setdefault(key, []).append(PortEvent(indices, event.status, event.error))
        return payloads


class FaultInterruptForwarder:
    """Hands CPO fault interrupts to the fault-indication task."""

    def __init__(self, chassis):
        self._chassis = chassis
        self._task = None

    def start(self):
        """Start the fault-indication task once.

        It starts as soon as the interrupt nodes are polled, not at the first
        interrupt: its lane-code sweep is what reports a fault whose interrupt
        was lost.
        """
        if self._task is None:
            from . import fault_indication_task
            task = fault_indication_task.FaultIndicationTask(self._chassis)
            task.start()
            self._task = task

    def is_running(self):
        return self._task is not None and self._task.is_alive()

    def forward(self, notification):
        # The read acknowledged the interrupt. Zero is the first-poll wake-up,
        # or a second fault consumed by the read of the first, which the
        # task's lane-code sweep recovers.
        if notification.value == 0:
            logger.log_debug(f'CPO fault interrupt for SFP {notification.port.sdk_index} read back 0, nothing enqueued')
            return
        self.start()
        # FaultIndicationTask compares with timezone-free UTC latch times.
        arrival = datetime.now(timezone.utc).replace(tzinfo=None)
        self._task.enqueue_interrupt(notification.port, arrival)

    def stop(self):
        if self._task is not None:
            self._task.stop()


class ModuleEventPoller(threading.Thread):
    """Polls ASIC readiness and all module nodes, and dispatches the events."""

    @classmethod
    def create(cls, chassis, observers):
        """Assemble the poller for the platform's module management mode."""
        asic_monitor = AsicEventMonitor(DeviceDataManager.get_asic_count())
        try:
            if DeviceDataManager.is_module_host_management_mode():
                handler = SoftwareMgmtHandler(chassis, asic_monitor.is_ready)
            else:
                handler = FirmwareMgmtHandler(chassis)
            return cls(chassis, handler, observers, asic_monitor)
        except Exception:
            asic_monitor.close()
            # Chassis._wait_module_events() catches and logs this startup error.
            raise

    def __init__(self, chassis, handler, observers, asic_monitor, registry=None, router=None, forwarder=None):
        super().__init__(name='ModuleEventPoller', daemon=True)
        self._chassis = chassis
        self._handler = handler
        self._observers = observers
        self._asic_monitor = asic_monitor
        self._registry = registry or ModuleNodeRegistry()
        self._router = router or ModuleEventRouter()
        self._forwarder = forwarder or FaultInterruptForwarder(chassis)
        self._shutdown_event = utils.get_shutdown_event()
        self._polling_initialized = False
        self._recovering = False
        self._asic_ports_to_register = {}
        self._read_errors = set()   # ports with a read error logged, until they read again
        self.error = None

    def recover_from(self, previous):
        """Set up a new worker to reconcile against current ASIC and module state."""
        self._asic_monitor.inherit_status(previous._asic_monitor)
        # The old poller has exited. Keep its live worker, queue and fault
        # history even if it is still processing an interrupt.
        if previous._forwarder.is_running():
            self._forwarder = previous._forwarder
        self._recovering = True

    def run(self):
        try:
            try:
                while not self._shutdown_event.is_set():
                    self.run_once(MAX_POLL_WAIT_MS)
            finally:
                self.close()
        except Exception as error:
            self.error = error
            logger.log_error(f'Module event poller failed: {error!r}')
            for observer in self._observers.values():
                observer.wake()

    def close(self):
        """Release resources from the worker, or if the thread failed to start."""
        with ExitStack() as cleanup:
            cleanup.callback(self._asic_monitor.close)
            cleanup.callback(self._registry.close)
            if self._shutdown_event.is_set():
                self._forwarder.stop()

    def run_once(self, timeout_ms):
        """Run one polling cycle.

        Args:
            timeout_ms (float): longest wait for a notification, capped at MAX_POLL_WAIT_MS
        """
        if self._shutdown_event.is_set():
            return
        begin = time.monotonic()
        # 1. Get ASIC readiness.
        asic_module_removals = self._check_asic_readiness()
        # 2. Prepare modules.
        prepared_events = self._handler.prepare_modules()
        if self._shutdown_event.is_set():
            return
        # 3. Update module node registrations.
        self._update_node_registration()
        # 4. Wait for changes, or collect available notifications immediately
        # if there are already events or work ready to handle.
        poll_timeout = self._get_poll_timeout_ms(timeout_ms, bool(asic_module_removals or prepared_events))
        notified = self._registry.poll(poll_timeout)
        if self._shutdown_event.is_set():
            return
        # 5. Get ASIC readiness again. Close nodes for ASICs that went down
        # before handling their notifications. Remember ASICs that came up so
        # their node registrations can be updated in stage 3 of the next cycle.
        asic_module_removals.update(self._apply_asic_transitions())
        # 6. Handle module changes.
        had_node_read_error, module_events, lost_ports = self._handle_module_changes(notified)
        invalidated = dict(asic_module_removals)
        for port in lost_ports:
            invalidated[port] = ModuleEvent(port, SFP_STATUS_REMOVED, None)
        if self._shutdown_event.is_set():
            return
        # 7. Finish pending work and publish the latest event per port.
        removals_this_cycle = set(invalidated)
        removals_this_cycle.update(event.port for event in module_events if event.status == SFP_STATUS_REMOVED)
        events_from_pending_work = self._handler.finish_pending_work(removals_this_cycle)
        module_events.extend(events_from_pending_work)

        # Module state changes can change the nodes to watch. Reconcile them
        # in stage 3 of the next cycle, including changes with no xcvrd status.
        ports_to_refresh = list(dict.fromkeys(event.port for event in module_events
                                             if event.port not in invalidated))
        if ports_to_refresh:
            self._registry.schedule_registration(ports_to_refresh)
        # Keep removals even when a replacement is ready in the same cycle.
        events = [event for event in prepared_events + module_events if event.port not in invalidated]
        dispatched = self._deliver_module_events(events, invalidated.values())

        if had_node_read_error and not dispatched:
            # A failing node can wake poll immediately on every cycle. Back
            # off when nothing was dispatched, with a wait shutdown can interrupt.
            now = time.monotonic()
            sleep_time = min(READ_ERROR_DELAY_SECS, timeout_ms / 1000) - (now - begin)
            if sleep_time > READ_ERROR_MIN_SLEEP_SECS:
                next_work_at = self._next_work_at()
                if next_work_at is not None:
                    sleep_time = min(sleep_time, next_work_at - now)
                if sleep_time > 0:
                    self._shutdown_event.wait(sleep_time)

    def _next_work_at(self):
        handler_deadline = self._handler.next_work_at()
        read_deadline = self._registry.next_read_at()
        if handler_deadline is None:
            return read_deadline
        if read_deadline is None:
            return handler_deadline
        return min(handler_deadline, read_deadline)

    def _get_poll_timeout_ms(self, timeout_ms, events_pending):
        if events_pending or self._handler.has_pending_work():
            return 0
        poll_timeout = min(timeout_ms, MAX_POLL_WAIT_MS)
        next_work_at = self._next_work_at()
        if next_work_at is not None:
            remaining_ms = math.ceil((next_work_at - time.monotonic()) * 1000)
            poll_timeout = min(poll_timeout, max(0, remaining_ms))
        return poll_timeout

    def _check_asic_readiness(self):
        if self._polling_initialized:
            return self._apply_asic_transitions()
        fileno = self._asic_monitor.fileno()
        if fileno is not None:
            self._registry.watch_readable_fd(fileno)
        # The first read sets the baseline that gates module registration.
        # A replacement worker compares it with the previous worker's state.
        if not self._recovering:
            return self._apply_asic_transitions()

        transitions = self._asic_monitor.read_transitions()
        self._recovering = False
        self._chassis.initialize_sfp()
        recovered_asics = {asic_index for asic_index, ready in transitions if ready}
        ports_by_asic = {}
        for port in self._chassis.get_sfp_list_for_polling():
            ports_by_asic.setdefault(port.get_asic_index(), []).append(port)
        ready_ports = []
        removals = {}
        for asic_index, ports in ports_by_asic.items():
            if self._asic_monitor.is_ready(asic_index):
                if asic_index in recovered_asics:
                    self._handler.on_asic_up(asic_index, ports)
                ready_ports.extend(ports)
            else:
                removals.update(self._asic_down(asic_index, ports))
        self._handler.on_poller_restart(ready_ports)
        return removals

    def _update_node_registration(self):
        if not self._polling_initialized:
            # Preparation creates the ports before their first registration.
            self._registry.schedule_registration(self._chassis.get_sfp_list_for_polling())
            self._polling_initialized = True
        for ports in self._asic_ports_to_register.values():
            self._registry.schedule_registration(ports)
        self._asic_ports_to_register.clear()
        self._registry.reconcile(self._can_register, self._handler)
        if self._registry.has_node(SFP_SYSFS_INTERRUPT):
            self._forwarder.start()

    def _handle_module_changes(self, notified):
        events = []
        had_node_read_error = False
        lost_ports = set()
        for fileno in notified:
            if self._shutdown_event.is_set():
                return had_node_read_error, [], {}
            entry = self._registry.lookup(fileno)
            if entry is None:
                # The ASIC watch, or a node closed by an ASIC-down above
                continue
            port = entry[0]
            if port in lost_ports:
                continue
            try:
                notification = self._registry.read(fileno)
            except (OSError, ValueError) as e:
                had_node_read_error = True
                self._on_read_error(port, e)
                if isinstance(e, OSError) and e.errno == errno.ENODEV:
                    if entry[2] == SFP_SYSFS_INTERRUPT:
                        self._registry.retire_interrupt(fileno)
                    else:
                        lost_ports.add(port)
                else:
                    self._registry.retry_read(fileno)
                continue
            self._read_errors.discard(port)
            if notification.node == SFP_SYSFS_INTERRUPT:
                self._forwarder.forward(notification)
                continue
            events.extend(self._handler.handle(notification))
        if lost_ports:
            # ENODEV identifies stale handles, not the scope of a reset.
            self._registry.unregister(lost_ports)
            self._handler.on_nodes_lost(lost_ports)
            self._registry.schedule_registration(lost_ports)
        return had_node_read_error, events, lost_ports

    def _apply_asic_transitions(self):
        module_removals = {}
        for asic_index, ready in self._asic_monitor.read_transitions():
            ports = self._asic_ports(asic_index)
            if ready:
                logger.log_notice(f'ASIC {asic_index} is ready, recovering its {len(ports)} modules')
                self._handler.on_asic_up(asic_index, ports)
                self._asic_ports_to_register[asic_index] = ports
            else:
                logger.log_notice(f'ASIC {asic_index} is not ready, removing its {len(ports)} modules')
                module_removals.update(self._asic_down(asic_index, ports))
        return module_removals

    def _asic_down(self, asic_index, ports):
        self._asic_ports_to_register.pop(asic_index, None)
        self._registry.unregister(ports)
        return {event.port: event for event in self._handler.on_asic_down(asic_index, ports)}

    def _can_register(self, port):
        return self._asic_monitor.is_ready(port.get_asic_index()) and self._handler.can_register(port)

    def _asic_ports(self, asic_index):
        return [port for port in self._chassis.get_sfp_list_for_polling()
                if port.get_asic_index() == asic_index]

    def _on_read_error(self, port, error):
        if port not in self._read_errors:
            self._read_errors.add(port)
            logger.log_warning(f'Failed to read module node of SFP {port.sdk_index}: {error}')

    def _deliver_module_events(self, events, removals):
        payloads = self._router.route([*events, *removals])
        # Invalidate every affected bank before a reader can see a replacement.
        removed = {index: SFP_STATUS_REMOVED for updates in payloads.values()
                   for event in updates if event.status == SFP_STATUS_REMOVED for index in event.indices}
        if removed:
            self._chassis.reinit_sfps(removed)
        for key, updates in payloads.items():
            observer = self._observers.get(key)
            if observer is None:
                logger.log_warning(f'No observer for {key} events, dropped {updates}')
                continue
            logger.log_notice(f'Sending {key} change event: {updates}')
            observer.publish(updates)
        return bool(payloads)
