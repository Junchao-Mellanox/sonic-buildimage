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
"""The module detection flow: bringing a module from plugged to usable.

MDF is the state machine that decides, for a module that has just appeared,
whether the host or the firmware drives it, and gets it powered and out of
reset either way. It is the one concern that spans both directions - it reads
the driver's view through the module-sysfs layer and the module's own answers
through the xcvr layer - which is why it is its own component rather than a
member of either.

A port owns its `state`, and the polling members branch on it: which file
descriptors a module is watched through depends on whether it ended up under
host or firmware control.

Nothing here is inherited. `ModuleDetectionFlow` is a class of static
functions that take the port they act on, so a CPO port and a pluggable port
run one flow off one state machine and one action table without either class
having to be in the other's ancestry.
"""

import time
from contextvars import ContextVar

from sonic_py_common.logger import Logger

from . import utils
from .nvidia_sysfs_eeprom import EepromReadPending, RETRY_SLEEP_SEC, deferred_read_attempts
from .device_data import DeviceDataManager
from .module_xcvr import SFP_FW_CONTROL, SFP_SW_CONTROL
from .module_sysfs import (
    SFP_STATUS_INSERTED,
    SFP_STATUS_REMOVED,
    SFP_SYSFS_HW_PRESENT,
    SFP_SYSFS_POWER_GOOD,
    SFP_SYSFS_PRESENT,
)

logger = Logger()

STATE_DOWN = 'Down'                             # Initial state
STATE_INIT = 'Initializing'                     # Module starts initializing, check module present, also power on the module if need
STATE_RESETTING = 'Resetting'                   # Module is resetting the firmware
STATE_POWERED_ON = 'Power On'                   # Module is powered on, module firmware has been loaded, check module power is in good state
STATE_SW_CONTROL = 'Software Control'           # Module is under software control
STATE_FW_CONTROL = 'Firmware Control'           # Module is under firmware control
STATE_POWER_BAD = 'Power Bad'                   # Module power_good returns 0
STATE_POWER_LIMIT_ERROR = 'Exceed Power Limit'  # Module power exceeds cage power limit
STATE_NOT_PRESENT = 'Not Present'               # Module is not present

EVENT_START = 'Start'
EVENT_NOT_PRESENT = 'Not Present'
EVENT_RESET = 'Reset'
EVENT_POWER_ON = 'Power On'
EVENT_RESET_DONE = 'Reset Done'
EVENT_POWER_BAD = 'Power Bad'
EVENT_SW_CONTROL = 'Software Control'
EVENT_FW_CONTROL = 'Firmware Control'
EVENT_POWER_LIMIT_EXCEED = 'Power Limit Exceed'
EVENT_POWER_GOOD = 'Power Good'
EVENT_PRESENT = 'Present'

ACTION_ON_START = 'On Start'
ACTION_ON_RESET = 'On Reset'
ACTION_ON_POWERED = 'On Powered'
ACTION_ON_SW_CONTROL = 'On Software Control'
ACTION_ON_FW_CONTROL = 'On Firmware Control'
ACTION_ON_POWER_LIMIT_ERROR = 'On Power Limit Error'
ACTION_ON_CANCEL_WAIT = 'On Cancel Wait'

# States/actions for always firmware control ports
STATE_FCP_DOWN = 'Down(Firmware Control)'
STATE_FCP_INIT = 'Initializing(Firmware Control)'
STATE_FCP_NOT_PRESENT = 'Not Present(Firmware Control)'
STATE_FCP_PRESENT = 'Present(Firmware Control)'

ACTION_FCP_ON_START = 'On Start(Firmware Control)'

# A module in one of these states is parked waiting for an SDK poll event
# rather than mid-transition.
STABLE_STATES = (STATE_NOT_PRESENT, STATE_SW_CONTROL, STATE_FW_CONTROL,
                 STATE_POWER_BAD, STATE_POWER_LIMIT_ERROR, STATE_FCP_NOT_PRESENT,
                 STATE_FCP_PRESENT)

# Resetting a module reloads its firmware, which the standard allows up to
# three seconds for.
MODULE_RESET_MAX_WAIT_SECONDS = 3.5
MODULE_RESET_POLL_INTERVAL_SECONDS = 0.5

EEPROM_READY_POLL_INTERVAL_SECONDS = 0.1


class ModuleDetectionFlow:
    """The detection flow, shared by every port class that runs one.

    Not a base class: every member is a static function taking the port it
    acts on, so a port runs the flow by calling in rather than by inheriting.
    The state machine, its action table and the wait-ready task are class
    attributes, which is what makes all ports share one of each.

    A port only has to hold `state` and `processing_insert_event`, and to
    expose the three accessors `StateMachine` drives an entity through -
    `get_state`, `change_state` and `on_action`.
    """

    # The shared state machine can run in startup callers or the poller.
    # Only the latter supplies a place to resume interrupted power checks.
    power_retries = ContextVar('power_retries', default=None)
    sm = None
    action_table = None
    wait_ready_task = None

    @staticmethod
    def init_detection_flow(sfp, sdk_index):
        """Place a port at the start of the flow it is configured for."""
        fw_control_ports = DeviceDataManager.get_always_fw_control_ports()
        if not fw_control_ports or sdk_index not in fw_control_ports:
            sfp.flow_start_state = STATE_DOWN
        else:
            sfp.flow_start_state = STATE_FCP_DOWN
        ModuleDetectionFlow.restart_detection_flow(sfp)

    @staticmethod
    def restart_detection_flow(sfp):
        """Place a port back at the start of the flow init_detection_flow chose for it.

        The chassis can replace sdk_index after the port is created (the CPO
        service port), so the flow is not chosen again from it.
        """
        sfp.state = sfp.flow_start_state
        sfp.processing_insert_event = False

    @classmethod
    def get_state_machine(cls):
        """Get state machine object, create if not exists

        Returns:
            object: state machine object
        """
        if not cls.sm:
            from .state_machine import StateMachine
            sm = StateMachine()
            sm.add_state(STATE_DOWN).add_transition(EVENT_START, STATE_INIT)
            sm.add_state(STATE_INIT).set_entry_action(ACTION_ON_START) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT) \
              .add_transition(EVENT_RESET, STATE_RESETTING) \
              .add_transition(EVENT_POWER_ON, STATE_POWERED_ON) \
              .add_transition(EVENT_FW_CONTROL, STATE_FW_CONTROL)  # for warm reboot, cable might be in firmware control at startup
            sm.add_state(STATE_RESETTING).set_entry_action(ACTION_ON_RESET) \
              .add_transition(EVENT_RESET_DONE, STATE_POWERED_ON) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT, ACTION_ON_CANCEL_WAIT)
            sm.add_state(STATE_POWERED_ON).set_entry_action(ACTION_ON_POWERED) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT) \
              .add_transition(EVENT_POWER_BAD, STATE_POWER_BAD) \
              .add_transition(EVENT_SW_CONTROL, STATE_SW_CONTROL) \
              .add_transition(EVENT_FW_CONTROL, STATE_FW_CONTROL)
            sm.add_state(STATE_SW_CONTROL).set_entry_action(ACTION_ON_SW_CONTROL) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT) \
              .add_transition(EVENT_POWER_LIMIT_EXCEED, STATE_POWER_LIMIT_ERROR) \
              .add_transition(EVENT_POWER_BAD, STATE_POWER_BAD)
            sm.add_state(STATE_FW_CONTROL).set_entry_action(ACTION_ON_FW_CONTROL) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT)
            sm.add_state(STATE_POWER_BAD).add_transition(EVENT_POWER_GOOD, STATE_POWERED_ON) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT)
            sm.add_state(STATE_NOT_PRESENT).add_transition(EVENT_PRESENT, STATE_INIT)
            sm.add_state(STATE_POWER_LIMIT_ERROR).set_entry_action(ACTION_ON_POWER_LIMIT_ERROR) \
              .add_transition(EVENT_POWER_GOOD, STATE_POWERED_ON) \
              .add_transition(EVENT_NOT_PRESENT, STATE_NOT_PRESENT)

            cls.action_table = {}
            cls.action_table[ACTION_ON_START] = cls.action_on_start
            cls.action_table[ACTION_ON_RESET] = cls.action_on_reset
            cls.action_table[ACTION_ON_POWERED] = cls.action_on_powered
            cls.action_table[ACTION_ON_SW_CONTROL] = cls.action_on_sw_control
            cls.action_table[ACTION_ON_FW_CONTROL] = cls.action_on_fw_control
            cls.action_table[ACTION_ON_CANCEL_WAIT] = cls.action_on_cancel_wait
            cls.action_table[ACTION_ON_POWER_LIMIT_ERROR] = cls.action_on_power_limit_error

            # For always firmware control ports
            sm.add_state(STATE_FCP_DOWN).add_transition(EVENT_START, STATE_FCP_INIT)
            sm.add_state(STATE_FCP_INIT).set_entry_action(ACTION_FCP_ON_START) \
              .add_transition(EVENT_NOT_PRESENT, STATE_FCP_NOT_PRESENT) \
              .add_transition(EVENT_PRESENT, STATE_FCP_PRESENT)
            sm.add_state(STATE_FCP_NOT_PRESENT).add_transition(EVENT_PRESENT, STATE_FCP_PRESENT)
            sm.add_state(STATE_FCP_PRESENT).add_transition(EVENT_NOT_PRESENT, STATE_FCP_NOT_PRESENT)

            cls.action_table[ACTION_FCP_ON_START] = cls.action_fcp_on_start

            cls.sm = sm

        return cls.sm

    @classmethod
    def action_on_start(cls, sfp):
        sdk_index = sfp.get_sdk_index()
        if sfp.get_control_type() == SFP_FW_CONTROL:
            logger.log_info(f'SFP {sdk_index} is already FW control, probably in warm reboot')
            cls.on_event(sfp, EVENT_FW_CONTROL)
            return

        if not sfp.get_hw_present():
            logger.log_info(f'SFP {sdk_index} is not present')
            cls.on_event(sfp, EVENT_NOT_PRESENT)
            return

        if not sfp.get_power_on():
            logger.log_info(f'SFP {sdk_index} is not powered on')
            sfp.set_power(True)
            sfp.set_hw_reset(1)
            cls.on_event(sfp, EVENT_RESET)
        else:
            if not sfp.get_reset_state():
                logger.log_info(f'SFP {sdk_index} is in reset state')
                sfp.set_hw_reset(1)
                cls.on_event(sfp, EVENT_RESET)
            else:
                if not sfp.processing_insert_event:
                    cls.on_event(sfp, EVENT_POWER_ON)
                else:
                    sfp.processing_insert_event = False
                    logger.log_info(f'SFP {sdk_index} is processing insert event and needs to wait module ready')
                    cls.on_event(sfp, EVENT_RESET)

    @classmethod
    def action_fcp_on_start(cls, sfp):
        present = utils.read_int_from_file(sfp._module_attr_path(SFP_SYSFS_PRESENT))
        if present:
            cls.on_event(sfp, EVENT_PRESENT)
        else:
            cls.on_event(sfp, EVENT_NOT_PRESENT)

    @classmethod
    def action_on_reset(cls, sfp):
        logger.log_info(f'SFP {sfp.get_sdk_index()} is scheduled to wait for resetting done')
        cls.get_wait_ready_task().schedule_wait(sfp.get_sdk_index())

    @classmethod
    def action_on_powered(cls, sfp):
        retries = cls.power_retries.get()
        if retries is None:
            return cls._check_powered_module(sfp)

        _, attempts = retries.pop(sfp, (None, {}))
        token = deferred_read_attempts.set(attempts)
        try:
            cls._check_powered_module(sfp)
        except EepromReadPending:
            # An entry action may already have entered SW_CONTROL to check
            # power. Keep the port unpublished until that check finishes.
            sfp.change_state(STATE_POWERED_ON)
            retries[sfp] = (time.monotonic() + RETRY_SLEEP_SEC, attempts)
        finally:
            deferred_read_attempts.reset(token)

    @classmethod
    def _check_powered_module(cls, sfp):
        if not sfp.get_power_good():
            logger.log_error(f'SFP {sfp.get_sdk_index()} is not in power good state')
            cls.on_event(sfp, EVENT_POWER_BAD)
            return

        control_type = sfp.determine_control_type()
        if control_type == SFP_SW_CONTROL:
            cls.on_event(sfp, EVENT_SW_CONTROL)
        else:
            cls.on_event(sfp, EVENT_FW_CONTROL)

    @classmethod
    def action_on_sw_control(cls, sfp):
        if not sfp.check_power_capability():
            cls.on_event(sfp, EVENT_POWER_LIMIT_EXCEED)
            return

        sfp.update_i2c_frequency()
        sfp.disable_tx_for_sff_optics()
        logger.log_info(f'SFP {sfp.get_sdk_index()} is set to software control')

    @classmethod
    def action_on_fw_control(cls, sfp):
        if sfp.get_control_type() != SFP_FW_CONTROL:
            logger.log_info(f'SFP {sfp.get_sdk_index()} is set to firmware control')
            sfp.set_control_type(SFP_FW_CONTROL)

    @classmethod
    def action_on_cancel_wait(cls, sfp):
        cls.get_wait_ready_task().cancel_wait(sfp.get_sdk_index())

    @classmethod
    def action_on_power_limit_error(cls, sfp):
        logger.log_info(f'SFP {sfp.get_sdk_index()} is powered off due to exceeding power limit')
        sfp.set_power(False)
        sfp.set_hw_reset(0)

    @classmethod
    def get_wait_ready_task(cls):
        """Get SFP wait ready task. Create if not exists.

        Returns:
            object: an instance of WaitSfpReadyTask
        """
        if not cls.wait_ready_task:
            from .wait_sfp_ready_task import WaitSfpReadyTask
            cls.wait_ready_task = WaitSfpReadyTask()
        return cls.wait_ready_task

    @classmethod
    def on_event(cls, sfp, event):
        """Called when a state machine event arrives

        Args:
            sfp (object): the module the event is for
            event (str): State machine event
        """
        cls.get_state_machine().on_event(sfp, event)

    @staticmethod
    def in_stable_state(sfp):
        """Indicate whether this module is in a stable state. 'Stable state' means the module is pending on a polling event
        from SDK.

        Args:
            sfp (object): the module to check

        Returns:
            bool: True if the module is in a stable state
        """
        return sfp.state in STABLE_STATES

    @staticmethod
    def _presence_poll_types(sfp):
        """The presence nodes that tell this module's plug state in its current state.

        Args:
            sfp (object): the module to answer for

        Returns:
            list: poll types
        """
        if sfp.state == STATE_FW_CONTROL or sfp.state == STATE_FCP_NOT_PRESENT or sfp.state == STATE_FCP_PRESENT:
            return [SFP_SYSFS_PRESENT]
        return [SFP_SYSFS_HW_PRESENT, SFP_SYSFS_POWER_GOOD]

    @staticmethod
    def poll_types(sfp):
        """The sysfs nodes this module polls in its current state.

        A missing presence node means the module itself is not ready. An extra
        node is optional: a port whose interrupt node is missing still has
        plug events worth polling.

        Args:
            sfp (object): the module to answer for

        Returns:
            tuple: (required poll types, optional poll types)
        """
        return ModuleDetectionFlow._presence_poll_types(sfp), list(sfp.extra_poll_types)

    @staticmethod
    def is_dummy_event(sfp, fd_type, fd_value):
        """Check whether an event is dummy event

        Args:
            sfp (object): the module the event arrived on
            fd_type (str): polling sysfs type
            fd_value (int): polling sysfs value

        Returns:
            bool: True if the event is a dummy event
        """
        if fd_type == SFP_SYSFS_HW_PRESENT or fd_type == SFP_SYSFS_PRESENT:
            if fd_value == int(SFP_STATUS_INSERTED):
                return sfp.state in (STATE_POWERED_ON, STATE_SW_CONTROL, STATE_FW_CONTROL, STATE_POWER_BAD,
                                     STATE_POWER_LIMIT_ERROR, STATE_FCP_PRESENT, STATE_RESETTING)
            elif fd_value == int(SFP_STATUS_REMOVED):
                return sfp.state in (STATE_NOT_PRESENT, STATE_FCP_NOT_PRESENT)
        elif fd_type == SFP_SYSFS_POWER_GOOD:
            if fd_value == 1:
                return sfp.state in (STATE_POWERED_ON, STATE_SW_CONTROL, STATE_NOT_PRESENT, STATE_RESETTING)
            else:
                return sfp.state in (STATE_POWER_BAD, STATE_POWER_LIMIT_ERROR, STATE_NOT_PRESENT)
        return False

    @staticmethod
    def wait_sfp_eeprom_ready(sfp_list, wait_time):
        shutdown_event = utils.get_shutdown_event()
        not_ready_list = sfp_list

        while wait_time > 0 and not shutdown_event.is_set():
            not_ready_list = [s for s in not_ready_list
                              if s.state == STATE_FW_CONTROL and s._read_eeprom(0, 1, False)[0] is None]
            if not not_ready_list or shutdown_event.wait(EEPROM_READY_POLL_INTERVAL_SECONDS):
                return
            wait_time -= EEPROM_READY_POLL_INTERVAL_SECONDS

        if not shutdown_event.is_set():
            for s in not_ready_list:
                logger.log_error(f'SFP {s.sdk_index} eeprom is not ready')

    @classmethod
    def initialize_sfp_modules(cls, sfp_list, wait=True):
        """Initialize all modules. Only applicable when module host management is enabled

        Args:
            sfp_list (object): the sfps to initialize, one per module
            wait (bool): wait for the modules in reset. When False, the
                caller handles their reset completions from the wait-ready task.
        """
        shutdown = utils.get_shutdown_event()
        if shutdown.is_set():
            return
        wait_ready_task = cls.get_wait_ready_task()
        wait_ready_task.start_once()

        for s in sfp_list:
            if shutdown.is_set():
                return
            # A module that was initialized before (for example, before an ASIC
            # reset) is in a later state, which does not accept EVENT_START.
            cls.restart_detection_flow(s)
            cls.on_event(s, EVENT_START)

        if not wait:
            return

        # An initialization can cover only some ASICs. Consume their completions
        # by SDK index and leave the rest for the poller.
        sfps = {s.sdk_index: s for s in sfp_list}
        deadline = time.monotonic() + MODULE_RESET_MAX_WAIT_SECONDS
        while not shutdown.is_set():
            remaining = deadline - time.monotonic()
            timeout = max(0, min(remaining, MODULE_RESET_POLL_INTERVAL_SECONDS))
            if not wait_ready_task.wait_for_ready(sfps, timeout) or shutdown.is_set():
                break
            for sfp_index in wait_ready_task.get_ready_set(sfps):
                logger.log_debug(f'SFP {sfp_index} is recovered from resetting state')
                cls.on_event(sfps[sfp_index], EVENT_RESET_DONE)
            if remaining <= 0:
                break

        if shutdown.is_set():
            return

        # Verify that all modules are in a stable state
        for s in sfp_list:
            if not cls.in_stable_state(s):
                logger.log_error(f'SFP {s.sdk_index} is not in stable state after initializing, state={s.state}')
            logger.log_notice(f'SFP {s.sdk_index} is in state {s.state} after module initialization')

        cls.wait_sfp_eeprom_ready(sfp_list, 2)
