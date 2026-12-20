#
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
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

from . import module_event_backend
from . import utils
from .device_data import DeviceDataManager
from sonic_py_common.logger import Logger

import atexit
import os
import stat
import sys
import tempfile
import threading
import time
import fcntl

MODULE_READY_MAX_WAIT_TIME = 300
MODULE_READY_CHECK_INTERVAL = 5
# pmon's /tmp is bind-mounted from host /tmp/nv-syncd-shared/, so pick the equivalent path per context.
NV_SYNCD_SHARED_DIR = '/tmp/nv-syncd-shared'
ASIC_READY_DIR = os.path.join(NV_SYNCD_SHARED_DIR, 'asic_ready') if utils.is_host() else '/tmp/asic_ready'
ASIC_READY_FILE_PREFIX = 'module_host_mgmt_asic_ready'
DEDICATE_INIT_DAEMON = 'xcvrd'
# xcvrd runs as root in pmon and writes the partial marker with mode 0644.
PARTIAL_READY_OWNER_UID = 0
MAX_PARTIAL_READY_BYTES = 64 * 1024


def get_asic_ready_file_path(asic_id, partial=False):
    """Return the full or partial readiness marker path for an ASIC (e.g. 0 or 'asic0')."""
    if isinstance(asic_id, str) and asic_id.startswith('asic'):
        suffix = asic_id
    else:
        suffix = f'asic{asic_id}'
    path = os.path.join(ASIC_READY_DIR, f'{ASIC_READY_FILE_PREFIX}_{suffix}')
    return f'{path}.partial' if partial else path


def _read_partial_ready_marker(path):
    # Reject symlinks and use a nonblocking open to check the file type before reading.
    flags = os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        with open(path, 'rb', opener=lambda name, open_flags: os.open(name, open_flags | flags)) as marker:
            info = os.fstat(marker.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != PARTIAL_READY_OWNER_UID
                    or info.st_mode & 0o022 or info.st_size > MAX_PARTIAL_READY_BYTES):
                return b''
            contents = marker.read(MAX_PARTIAL_READY_BYTES + 1)
    except OSError:
        return b''
    # Keep the read bounded even if the file grew after the metadata check.
    return contents if len(contents) <= MAX_PARTIAL_READY_BYTES else b''


def is_module_initialized(asic_id, sdk_index):
    """Check the full ASIC marker or the modules published during partial recovery."""
    ready_file = get_asic_ready_file_path(asic_id)
    if os.path.exists(ready_file):
        return True
    indices = _read_partial_ready_marker(get_asic_ready_file_path(asic_id, partial=True)).split()
    # Initialization may have replaced the partial marker with the full one.
    return str(sdk_index).encode() in indices or os.path.exists(ready_file)


initialization_owner = False
logger = Logger()


class ModuleHostMgmtInitializer:
    """Responsible for initializing modules for host management mode.
    """
    def __init__(self):
        self.initialized = False
        self.lock = threading.Lock()
        self.asic_count = DeviceDataManager.get_asic_count()
        self.initialized_list = [False] * self.asic_count
        self._ports_to_initialize = {}
        self._initializing_ports = {}
        self._initialized_ports = {}
        nv_dir_existed = os.path.exists(NV_SYNCD_SHARED_DIR)
        os.makedirs(ASIC_READY_DIR, exist_ok=True)
        # chmod only when we created the dir
        if ASIC_READY_DIR.startswith(NV_SYNCD_SHARED_DIR) and not nv_dir_existed and os.getuid() == 0:
            # 0o777 is required: this directory is bind-mounted as /tmp into the syncd/pmon
            # containers, where apt (running as different users) must be able to write to it.
            # This is existing behaviour per: nv-syncd-shared.service
            # nosemgrep: python.lang.security.audit.insecure-file-permissions.insecure-file-permissions
            os.chmod(NV_SYNCD_SHARED_DIR, 0o777)

    def initialize(self, chassis, wait=True, is_asic_ready=None):
        """Start MDF for available modules and return newly initialized ports.

        Startup callers can wait for the first module nodes to appear. The
        poller supplies its ASIC readiness snapshot and never blocks on sysfs
        or on reset completion.
        """
        global initialization_owner
        if all(self.initialized_list):
            return []
        if utils.is_host() or not self.is_initialization_owner():
            chassis.initialize_sfp()
            return []

        from .module_detection_flow import ModuleDetectionFlow

        shutdown = utils.get_shutdown_event()
        if is_asic_ready is None:
            is_asic_ready = self._is_asic_ready
        with self.lock:
            if shutdown.is_set() or all(self.initialized_list):
                return []

            chassis.initialize_sfp()
            needed_asics = {i: [] for i, initialized in enumerate(self.initialized_list)
                            if not initialized and i not in self._ports_to_initialize}
            if needed_asics:
                self.remove_asics_from_ready_file(needed_asics)
                for port in chassis.get_sfp_list_for_polling():
                    asic_index = port.get_asic_index()
                    if asic_index in needed_asics:
                        needed_asics[asic_index].append(port)
                self._ports_to_initialize.update(needed_asics)

            deadline = time.monotonic() + MODULE_READY_MAX_WAIT_TIME
            initialized_ports = []
            while not shutdown.is_set():
                ready_asics = [asic for asic in self._ports_to_initialize if is_asic_ready(asic)]
                if not ready_asics:
                    break
                available = []
                late_by_asic = {}
                for asic in ready_asics:
                    late_ports = []
                    for port in self._ports_to_initialize[asic]:
                        if DeviceDataManager.is_sysfs_ready([port.sdk_index]):
                            available.append(port)
                        else:
                            late_ports.append(port)
                    late_by_asic[asic] = late_ports

                if available:
                    logger.log_notice('Starting module initialization for module host management')
                    initialization_owner = True
                    ModuleDetectionFlow.initialize_sfp_modules(available, wait=wait)
                if shutdown.is_set():
                    break
                for port in available:
                    self._initializing_ports.setdefault(port.get_asic_index(), {})[port] = None
                self._ports_to_initialize.update(late_by_asic)
                initialized_ports.extend(self._publish_initialized_ports(ready_asics))
                # Give xcvrd the ready modules so its poller can handle late
                # nodes. A missing sibling must never hold up its startup.
                if not wait or any(self.initialized_list) or self._initialized_ports or self._initializing_ports:
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    logger.log_error('Modules are not ready for ASICs {}'.format(ready_asics))
                    break
                shutdown.wait(min(1, remaining))
            return initialized_ports

    def _publish_initialized_ports(self, ready_asics):
        from .module_detection_flow import ModuleDetectionFlow

        initialized_ports = []
        for asic in ready_asics:
            resetting = self._initializing_ports.get(asic, {})
            complete = [port for port in resetting if ModuleDetectionFlow.in_stable_state(port)]
            if not self._ports_to_initialize[asic] and len(complete) == len(resetting):
                self.add_asics_to_ready_file([asic])
                self.initialized_list[asic] = True
                del self._ports_to_initialize[asic]
                self._initializing_ports.pop(asic, None)
                self._initialized_ports.pop(asic, None)
                logger.log_notice(f'Module initialization for module host management done for ASIC {asic}')
            elif complete:
                # Let get_presence() check modules that finished on this ASIC
                # while a peer still has missing sysfs nodes or is resetting.
                # The partial marker shares that progress with other processes.
                published = self._initialized_ports.get(asic, set()).union(complete)
                self._write_partial_ready_file(asic, published)
                self._initialized_ports[asic] = published
                for port in complete:
                    del resetting[port]
                if not resetting:
                    del self._initializing_ports[asic]
            initialized_ports.extend(complete)
        return initialized_ports

    def is_port_initialized(self, port):
        asic_index = port.get_asic_index()
        return self.initialized_list[asic_index] or port in self._initialized_ports.get(asic_index, ())

    def can_register(self, port):
        """MDF has selected the nodes to watch, including during reset."""
        return self.is_port_initialized(port) or port in self._initializing_ports.get(port.get_asic_index(), ())

    @staticmethod
    def _write_partial_ready_file(asic_index, ports):
        # Publish atomically for API callers outside xcvrd. Keep the full
        # ASIC marker and its fast path once every port has initialized.
        os.makedirs(ASIC_READY_DIR, exist_ok=True)
        path = get_asic_ready_file_path(asic_index, partial=True)
        with tempfile.NamedTemporaryFile(mode='w', dir=ASIC_READY_DIR, delete=False) as marker:
            try:
                marker.write(' '.join(str(port.sdk_index) for port in ports))
                marker.flush()
                os.fchmod(marker.fileno(), 0o644)
                os.replace(marker.name, path)
            except OSError:
                os.unlink(marker.name)
                raise

    @staticmethod
    def _is_asic_ready(asic_id):
        """Whether HW-MGMT reports the ASIC ready (asic_id is 0-based)."""
        return utils.read_int_from_file(
            module_event_backend.path(f'/var/run/hw-management/config/asic{asic_id + 1}_ready'), log_func=None) == 1

    def remove_asics_from_ready_file(self, asic_ids):
        """
        Remove Asic IDs from the asic ready files (one file per ASIC).
        Deletes the ready file for each given asic_id.
        Args:
            asic_ids (list): list of asic ids to remove (numbers)
        """
        for asic_id in asic_ids:
            for partial in (True, False):
                try:
                    os.remove(get_asic_ready_file_path(asic_id, partial=partial))
                except FileNotFoundError:
                    pass

    def add_asics_to_ready_file(self, asic_ids):
        """
        Add Asic IDs to the asic ready files (one file per ASIC).
        Creates or overwrites the ready file for each given asic_id.
        Args:
            asic_ids (list): list of asic ids to add (numbers)
        """
        os.makedirs(ASIC_READY_DIR, exist_ok=True)
        for asic_id in asic_ids:
            path = get_asic_ready_file_path(asic_id)
            with open(path, 'w') as file:
                file.write(f"asic{asic_id}\n")
            try:
                os.remove(get_asic_ready_file_path(asic_id, partial=True))
            except FileNotFoundError:
                pass

    def is_initialization_owner(self):
        """Indicate whether current thread is the owner of doing module initialization

        Returns:
            bool: True if current thread is the owner
        """
        cmd = os.path.basename(sys.argv[0])
        return DEDICATE_INIT_DAEMON in cmd
    
    def request_port_initialization(self, chassis, ports):
        """Retry MDF only for stale modules, keeping healthy siblings visible."""
        by_asic = {}
        for port in ports:
            by_asic.setdefault(port.get_asic_index(), set()).add(port)
        with self.lock:
            for asic, lost in by_asic.items():
                if self.initialized_list[asic]:
                    self._initialized_ports[asic] = {
                        port for port in chassis.get_sfp_list_for_polling() if port.get_asic_index() == asic
                    }
                elif asic not in self._ports_to_initialize:
                    # A full initialization is already requested.
                    continue
                healthy = self._initialized_ports.setdefault(asic, set())
                healthy.difference_update(lost)
                pending = self._ports_to_initialize.setdefault(asic, [])
                for port in lost:
                    self._initializing_ports.get(asic, {}).pop(port, None)
                    if port not in pending:
                        pending.append(port)
                self.initialized_list[asic] = False
                if not utils.is_host() and self.is_initialization_owner():
                    # Publish surviving ports before withdrawing the full marker.
                    self._write_partial_ready_file(asic, healthy)
                    try:
                        os.remove(get_asic_ready_file_path(asic))
                    except FileNotFoundError:
                        pass

    def request_initialization(self, asic_id):
        """Initialize the modules of an ASIC again on the next initialize() call.

        Every poller drops its local state. Only the owner can invalidate
        shared readiness, since a late observer may see the transition after
        the owner has already finished recovery.

        Args:
            asic_id (int): 0-based ASIC index
        """
        with self.lock:
            self.initialized_list[asic_id] = False
            self._ports_to_initialize.pop(asic_id, None)
            self._initializing_ports.pop(asic_id, None)
            self._initialized_ports.pop(asic_id, None)
            if not utils.is_host() and self.is_initialization_owner():
                self.remove_asics_from_ready_file([asic_id])
