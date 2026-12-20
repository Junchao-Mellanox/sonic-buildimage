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

import errno
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest

if sys.version_info.major == 3:
    from unittest import mock
else:
    import mock

test_path = os.path.dirname(os.path.abspath(__file__))
modules_path = os.path.dirname(test_path)
sys.path.insert(0, modules_path)

from sonic_platform import chassis
from sonic_platform import module_event
from sonic_platform import sfp
from sonic_platform.cpo import CpoPort
from sonic_platform.device_data import DeviceDataManager
from sonic_platform.module_detection_flow import (
    ModuleDetectionFlow, STATE_FCP_NOT_PRESENT, STATE_FCP_PRESENT, STATE_NOT_PRESENT, STATE_RESETTING, STATE_SW_CONTROL,
)
from sonic_platform.module_sysfs import SFP_SYSFS_INTERRUPT
from sonic_platform.module_xcvr import SFP_SW_CONTROL


class FakeAsicMonitor:
    """ASIC readiness the test sets, with no watch descriptor."""

    def __init__(self, asic_count=1):
        self.ready = {index: True for index in range(asic_count)}
        self.transitions = []

    def fileno(self):
        return None

    def is_ready(self, asic_index):
        return self.ready.get(asic_index, False)

    def read_transitions(self):
        transitions, self.transitions = self.transitions, []
        for asic_index, ready in transitions:
            self.ready[asic_index] = ready
        return transitions

    def close(self):
        pass


def make_poller(c, monitor=None):
    monitor = monitor or FakeAsicMonitor()
    if DeviceDataManager.is_module_host_management_mode():
        # one_sfp bypasses startup MDF. Its test ports are already initialized.
        c.module_host_mgmt_initializer.initialized_list = [True]
    with mock.patch.object(module_event, 'AsicEventMonitor', return_value=monitor):
        c._module_event_poller = module_event.ModuleEventPoller.create(c, c._module_event_observers)
    return c._module_event_poller, monitor


def next_batch(c, key=module_event.SFP_KEY):
    return c._module_event_observers[key].read_events() or {key: {}}


def run_cycle(c, key=module_event.SFP_KEY, timeout_ms=0):
    """Run one polling cycle and return the current changes for key."""
    c._module_event_poller.run_once(timeout_ms)
    return next_batch(c, key)


def poll_files(mock_get_fd, fd_types, value='1'):
    files = {}
    for fileno, fd_type in enumerate(fd_types, start=1):
        files[fd_type] = mock.MagicMock()
        files[fd_type].read = mock.MagicMock(return_value=value)
        files[fd_type].fileno = mock.MagicMock(return_value=fileno)
    mock_get_fd.side_effect = lambda fd_type: files.get(fd_type)
    return files


def one_sfp(host_mode):
    """Patches for a platform with one pluggable port."""
    patches = [
        mock.patch('sonic_platform.device_data.DeviceDataManager.is_module_host_management_mode',
                   mock.MagicMock(return_value=host_mode)),
        mock.patch('sonic_platform.device_data.DeviceDataManager.get_sfp_count', mock.MagicMock(return_value=1)),
        mock.patch('sonic_platform.chassis.extract_RJ45_ports_index', mock.MagicMock(return_value=[])),
        mock.patch('sonic_platform.chassis.build_cpo_port_map', mock.MagicMock(return_value=None)),
        mock.patch('sonic_platform.chassis.build_cpo_service_port_map', mock.MagicMock(return_value=None)),
    ]
    if host_mode:
        patches.append(mock.patch('sonic_platform.module_host_mgmt_initializer.ModuleHostMgmtInitializer.initialize',
                                  mock.MagicMock()))
        patches.append(mock.patch.object(sfp.SFP, 'is_eeprom_readable',
                                         mock.MagicMock(return_value=True)))
    else:
        patches.append(mock.patch('sonic_platform.chassis.Chassis.wait_sfp_ready_for_use',
                                  mock.MagicMock(return_value=True)))

    def decorate(func):
        for patch in reversed(patches):
            func = patch(func)
        return func
    return decorate


@pytest.mark.parametrize('host_mode', [False, True])
@mock.patch('select.poll')
def test_get_change_event_sfp_not_initialized(mock_poll, host_mode):
    """A missing node must not nest the return tuple or hide an ASIC removal."""
    @one_sfp(host_mode)
    def check():
        c = chassis.Chassis()
        c.initialize_sfp()
        port = c._sfp_list[0]
        port.state = sfp.STATE_SW_CONTROL
        port.get_fd = mock.Mock(return_value=None)
        mock_poll.return_value.poll.return_value = []
        poller, monitor = make_poller(c)
        with mock.patch.object(c, '_ensure_module_event_poller', return_value=poller):
            poller.run_once(0)
            port.get_fd.assert_called()
            assert c.get_change_event(timeout=10) == (True, {'sfp': {}})

            monitor.transitions = [(0, False)]
            poller.run_once(0)
            assert c.get_change_event(timeout=10) == (True, {'sfp': {1: '0'}, 'sfp_error': {}})

    check()


class TestLegacy:
    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.module_event.time.monotonic')
    @mock.patch('select.poll')
    def test_asic_recovery_with_no_second_presence_notification(self, mock_select, now):
        c = chassis.Chassis()
        port = c.get_sfp(1)
        port.get_fd = mock.Mock()
        poll_files(port.get_fd, ('present',))
        port.get_module_status = mock.Mock(return_value=sfp.SFP_STATUS_INSERTED)
        port.is_eeprom_readable = mock.Mock(return_value=True)
        _, monitor = make_poller(c)
        now.return_value = 100
        poll = mock_select.return_value.poll
        poll.return_value = [(1, 10)]
        assert run_cycle(c) == {'sfp': {}}

        monitor.transitions = [(0, False)]
        poll.return_value = []
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_REMOVED}
        monitor.transitions = [(0, True)]
        poll_files(port.get_fd, ('present',), value='1')
        poll.return_value = [(1, 10)]
        port.get_module_status.return_value = sfp.SFP_STATUS_REMOVED
        # The ASIC-down removal was already delivered. Keep the status retry.
        assert run_cycle(c) == {'sfp': {}}

        # Only status changes after the initial wakeup on the new descriptor.
        poll.return_value = []
        now.return_value = 101
        port.get_module_status.return_value = sfp.SFP_STATUS_INSERTED
        assert run_cycle(c, timeout_ms=1000)['sfp'] == {port.index: sfp.SFP_STATUS_INSERTED}
        poll.assert_called_with(0)
        assert run_cycle(c) == {'sfp': {}}

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.module_event.time.monotonic')
    @mock.patch('select.poll')
    @pytest.mark.parametrize(('inventory_present', 'status_present', 'registered_present', 'late_node'), [
        (False, True, True, False), (False, True, True, True), (True, False, False, False),
        (True, False, False, True), (True, True, True, False), (False, False, False, False),
        (True, False, True, False), (False, True, False, False),
        (True, False, True, True), (False, True, False, True),
    ], ids=['plug', 'plug-late-node', 'unplug', 'unplug-late-node', 'stable-present', 'stable-absent',
            'present-absent-present', 'absent-present-absent',
            'present-absent-present-late-node', 'absent-present-absent-late-node'])
    def test_first_registration_reconciles_with_startup_reads(
            self, mock_create_poll, mock_time, inventory_present, status_present, registered_present, late_node):
        c = chassis.Chassis()
        port = c.get_sfp(1)
        port.is_sw_control = mock.Mock(return_value=False)
        port._read_eeprom = mock.Mock(return_value=(0, None))
        port.get_module_status = mock.Mock()
        port.get_fd = mock.Mock()
        fd = poll_files(port.get_fd, ('present',))['present']
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = [(1, 10)]
        mock_time.return_value = 100

        # xcvrd initializes inventory and software status in separate passes.
        for present in (inventory_present, status_present):
            with mock.patch.object(sfp.utils, 'read_int_from_file', side_effect=[1, int(present)]):
                assert port.get_presence() is present

        make_poller(c)
        if late_node:
            port.get_fd.side_effect = None
            port.get_fd.return_value = None
            mock_poll.poll.return_value = []
            assert run_cycle(c) == {'sfp': {}}
            port.get_fd.return_value = fd
            mock_poll.poll.return_value = [(1, 10)]
            mock_time.return_value = 101

        status = sfp.SFP_STATUS_INSERTED if registered_present else sfp.SFP_STATUS_REMOVED
        port.get_module_status.return_value = status
        fd.read.return_value = status
        needs_correction = (inventory_present, status_present) != (registered_present, registered_present)
        expected = {port.index: status} if needs_correction else {}
        assert run_cycle(c)['sfp'] == expected
        mock_poll.poll.return_value = []
        assert run_cycle(c) == {'sfp': {}}

    @one_sfp(host_mode=False)
    @mock.patch('select.poll')
    @pytest.mark.parametrize(('error_code', 'error_bits', 'description'), [
        (5, sfp.SFP.SFP_ERROR_BIT_UNSUPPORTED_CABLE | sfp.SFP.SFP_ERROR_BIT_BLOCKING, None),
        (1, sfp.SFP.SFP_MLNX_ERROR_BIT_LONGRANGE_NON_MLNX_CABLE,
         sfp.SFP.SFP_MLNX_ERROR_DESCRIPTION_LONGRANGE_NON_MLNX_CABLE),
    ])
    def test_present_module_enters_error_before_first_watch(self, mock_create_poll, error_code,
                                                           error_bits, description):
        c = chassis.Chassis()
        port = c.get_sfp(1)
        port.is_sw_control = mock.Mock(return_value=False)
        port._read_eeprom = mock.Mock(return_value=(0, None))
        # Both the inventory and software status passes saw a healthy module.
        with mock.patch.object(sfp.utils, 'read_int_from_file', return_value=1):
            assert port.get_presence()
            assert port.get_presence()

        port.get_module_status = mock.Mock(return_value=sfp.SFP_STATUS_ERROR)
        port.get_fd = mock.Mock()
        poll_files(port.get_fd, ('present',), value='2')
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = [(1, 10)]
        make_poller(c)
        status = str(sfp.SFP.SFP_STATUS_BIT_INSERTED | error_bits)
        errors = {port.index: description} if description else {}
        with mock.patch.object(sfp.utils, 'read_int_from_file', return_value=error_code):
            assert run_cycle(c) == {'sfp': {port.index: status}, 'sfp_error': errors}
        mock_poll.poll.return_value = []
        assert run_cycle(c) == {'sfp': {}}

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.sfp.SFP.get_module_status')
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    def test_events(self, mock_create_poll, mock_get_fd, mock_status):
        c = chassis.Chassis()
        mock_status.return_value = sfp.SFP_STATUS_INSERTED
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = []
        poll_files(mock_get_fd, ('present',))
        make_poller(c)
        s = c.get_sfp(1)

        # no event
        assert run_cycle(c) == {'sfp': {}}
        # the first poll of the node is the dummy event of the SDK
        mock_poll.poll.return_value = [(1, 10)]
        assert run_cycle(c) == {'sfp': {}}
        # removal
        mock_status.return_value = sfp.SFP_STATUS_REMOVED
        assert run_cycle(c) == {'sfp': {s.index: sfp.SFP_STATUS_REMOVED}, 'sfp_error': {}}
        # error
        mock_status.return_value = sfp.SFP_STATUS_ERROR
        s.get_error_info_from_sdk_error_type = mock.MagicMock(return_value=('2', 'some error'))
        assert run_cycle(c) == {'sfp': {s.index: '2'}, 'sfp_error': {s.index: 'some error'}}

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.sfp.SFP.get_module_status', mock.MagicMock(return_value=sfp.SFP_STATUS_INSERTED))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    @mock.patch('sonic_platform.sfp.SFP.is_eeprom_readable', mock.Mock(return_value=True))
    @pytest.mark.parametrize('present, status, next_wakeup, still_present', [
        pytest.param('0', sfp.SFP_STATUS_REMOVED, True, True, id='separate-notifications'),
        pytest.param('1', sfp.SFP_STATUS_INSERTED, False, True, id='coalesced'),
        pytest.param('0', sfp.SFP_STATUS_INSERTED, True, True, id='replug-during-status-read'),
        pytest.param('1', sfp.SFP_STATUS_INSERTED, False, False, id='removed-again'),
    ])
    def test_fast_remove_insert(self, mock_create_poll, mock_get_fd, present, status, next_wakeup, still_present):
        """One flap produces a removal and at most one subsequent insertion."""
        c = chassis.Chassis()
        poll = mock_create_poll.return_value.poll
        poll.return_value = [(1, 10)]
        fd = poll_files(mock_get_fd, ('present',))['present']
        make_poller(c)
        port = c.get_sfp(1)
        assert run_cycle(c) == {'sfp': {}}     # dummy event

        fd.read.return_value = present
        port.get_module_status = mock.Mock(return_value=status)
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_REMOVED}
        assert next_batch(c) == {'sfp': {}}

        fd.read.return_value = '1'
        port.get_module_status.reset_mock()
        poll.return_value = [(1, 10)] if next_wakeup else []
        port.get_module_status.return_value = sfp.SFP_STATUS_INSERTED if still_present else sfp.SFP_STATUS_REMOVED
        expected = {port.index: sfp.SFP_STATUS_INSERTED} if still_present else {}
        assert run_cycle(c, timeout_ms=1000)['sfp'] == expected
        port.get_module_status.assert_called_once_with()
        if status == sfp.SFP_STATUS_INSERTED:
            poll.assert_called_with(0)
        poll.return_value = []
        assert run_cycle(c) == {'sfp': {}}

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.sfp.SFP.get_module_status', mock.MagicMock(return_value=sfp.SFP_STATUS_INSERTED))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    @pytest.mark.parametrize('timeout_ms, slept', [(1000, True), (0, False)])
    def test_a_read_error_backs_off_within_the_timeout(self, mock_create_poll, mock_get_fd,
                                                        timeout_ms, slept):
        c = chassis.Chassis()
        mock_create_poll.return_value.poll.return_value = [(1, 10)]
        files = poll_files(mock_get_fd, ('present',))
        files['present'].seek.side_effect = OSError(errno.EIO, 'seek failed')
        poller, _ = make_poller(c)

        with mock.patch.object(poller._shutdown_event, 'wait') as wait:
            assert run_cycle(c, timeout_ms=timeout_ms) == {'sfp': {}}
        files['present'].read.assert_not_called()
        assert wait.called == slept

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.module_event.time.monotonic')
    @mock.patch('select.poll')
    @pytest.mark.parametrize('malformed', ['', 'bad status'])
    @pytest.mark.parametrize('asic_down', [False, True])
    def test_retry_a_consumed_presence_notification(self, mock_create_poll, mock_time, malformed, asic_down):
        c = chassis.Chassis()
        port = c.get_sfp(1)
        port.get_module_status = mock.Mock(return_value=sfp.SFP_STATUS_INSERTED)
        port.get_fd = mock.Mock()
        fd = poll_files(port.get_fd, ('present',))['present']
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = [(1, 10)]
        mock_time.return_value = 100
        _, monitor = make_poller(c)
        assert run_cycle(c) == {'sfp': {}}

        fd.read.return_value = malformed
        assert run_cycle(c) == {'sfp': {}}
        fd.read.reset_mock()
        fd.read.return_value = '0'
        port.get_module_status.return_value = sfp.SFP_STATUS_REMOVED
        mock_poll.poll.return_value = []
        mock_time.return_value = 100.5
        assert run_cycle(c) == {'sfp': {}}
        fd.read.assert_not_called()

        if asic_down:
            monitor.transitions = [(0, False)]
        mock_time.return_value = 101
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_REMOVED}
        assert fd.read.call_count == (0 if asic_down else 1)
        mock_time.return_value = 133
        assert run_cycle(c) == {'sfp': {}}
        assert fd.read.call_count == (0 if asic_down else 1)

    @one_sfp(host_mode=False)
    @mock.patch('sonic_platform.sfp.SFP.get_module_status', mock.MagicMock(return_value=sfp.SFP_STATUS_INSERTED))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    @mock.patch('sonic_platform.sfp.SFP.is_eeprom_readable', mock.Mock(return_value=True))
    def test_stale_watch_reopens_and_reports_current_status(self, mock_create_poll, mock_get_fd):
        """ENODEV invalidates the module even while the ASIC stays ready."""
        c = chassis.Chassis()
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = [(1, 10)]
        files = poll_files(mock_get_fd, ('present',))
        files['present'].seek.side_effect = OSError(errno.ENODEV, 'No such device')
        poller, _ = make_poller(c)

        assert run_cycle(c) == {'sfp': {1: sfp.SFP_STATUS_REMOVED}, 'sfp_error': {}}
        files['present'].close.assert_called_once_with()
        assert poller._registry.lookup(1) is None

        # the node is back, and the ASIC reads ready
        files['present'].seek.side_effect = None
        mock_poll.poll.return_value = []
        assert run_cycle(c) == {'sfp': {1: sfp.SFP_STATUS_INSERTED}, 'sfp_error': {}}
        assert poller._registry.lookup(1) is not None


class TestHostManagement:
    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set')
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    def test_events(self, mock_create_poll, mock_get_fd, mock_ready):
        """
            1. no event, then the dummy event of the first poll
            2. a software control module is removed
            3. a firmware control module is inserted
            4. it reports an error, then it is removed
            5. a software control module is inserted
            6. power bad, then power good
        """
        c = chassis.Chassis()
        c.initialize_sfp()
        s = c._sfp_list[0]
        s.state = sfp.STATE_SW_CONTROL
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = []
        mock_ready.return_value = set()
        files = poll_files(mock_get_fd, ('hw_present', 'power_good', 'present'))
        poller, _ = make_poller(c)
        nodes = poller._registry._nodes

        assert run_cycle(c) == {'sfp': {}}
        mock_poll.poll.return_value = [(1, 10)]
        assert run_cycle(c) == {'sfp': {}}

        files['hw_present'].read.return_value = sfp.SFP_STATUS_REMOVED
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_REMOVED}
        assert s.state == sfp.STATE_NOT_PRESENT

        s.get_control_type = mock.MagicMock(return_value=sfp.SFP_SW_CONTROL)
        s.get_hw_present = mock.MagicMock(return_value=True)
        s.get_power_on = mock.MagicMock(return_value=True)
        s.get_reset_state = mock.MagicMock(return_value=True)
        s.get_power_good = mock.MagicMock(return_value=True)
        s.determine_control_type = mock.MagicMock(return_value=sfp.SFP_FW_CONTROL)
        s.set_control_type = mock.MagicMock()
        mock_ready.return_value = {s.sdk_index}
        files['hw_present'].read.return_value = sfp.SFP_STATUS_INSERTED
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_INSERTED}
        assert s.state == sfp.STATE_FW_CONTROL

        mock_ready.return_value = set()
        mock_poll.poll.return_value = [(3, 10)]
        files['present'].read.return_value = sfp.SFP_STATUS_ERROR
        s.get_error_info_from_sdk_error_type = mock.MagicMock(return_value=('2', 'some error'))
        assert run_cycle(c) == {'sfp': {s.index: '2'}, 'sfp_error': {s.index: 'some error'}}
        assert set(nodes) == {3}    # refreshed before the next poll

        files['present'].read.return_value = sfp.SFP_STATUS_REMOVED
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_REMOVED}
        assert s.state == sfp.STATE_NOT_PRESENT

        mock_ready.return_value = {s.sdk_index}
        mock_poll.poll.return_value = [(1, 10)]
        files['hw_present'].read.return_value = sfp.SFP_STATUS_INSERTED
        s.determine_control_type.return_value = sfp.SFP_SW_CONTROL
        s.check_power_capability = mock.MagicMock(return_value=True)
        s.update_i2c_frequency = mock.MagicMock()
        s.disable_tx_for_sff_optics = mock.MagicMock()
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_INSERTED}
        assert s.state == sfp.STATE_SW_CONTROL
        assert set(nodes) == {1, 2}    # not present selected the software-control nodes

        mock_ready.return_value = set()
        mock_poll.poll.return_value = [(2, 10)]
        files['power_good'].read.return_value = '0'
        assert run_cycle(c)['sfp'] == {s.index: '5'}
        assert s.state == sfp.STATE_POWER_BAD
        files['power_good'].read.return_value = '1'
        assert run_cycle(c)['sfp'] == {s.index: '1'}
        assert s.state == sfp.STATE_SW_CONTROL

    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set', mock.MagicMock(return_value=set()))
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.schedule_wait', mock.MagicMock())
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    @pytest.mark.parametrize('still_present', [True, False])
    def test_fast_remove_insert(self, mock_create_poll, mock_get_fd, still_present):
        c = chassis.Chassis()
        c.initialize_sfp()
        s = c._sfp_list[0]
        s.state = sfp.STATE_SW_CONTROL
        mock_create_poll.return_value.poll.return_value = [(1, 10)]
        poll_files(mock_get_fd, ('hw_present', 'power_good', 'present'))
        make_poller(c)
        s.get_control_type = mock.MagicMock(return_value=SFP_SW_CONTROL)
        s.get_hw_present = mock.MagicMock(return_value=True)
        s.get_power_on = mock.MagicMock(return_value=False)
        s.set_power = mock.MagicMock()
        s.set_hw_reset = mock.MagicMock()

        assert run_cycle(c) == {'sfp': {}}     # dummy event
        # the node changed but hw_present reads 1 again: the old module is
        # reported removed, and the new one is powered on and reset
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_REMOVED}
        assert s.state == sfp.STATE_NOT_PRESENT
        s.set_power.assert_not_called()
        mock_create_poll.return_value.poll.return_value = []
        s.get_hw_present.return_value = still_present
        assert run_cycle(c) == {'sfp': {}}
        if still_present:
            s.set_power.assert_called_once_with(True)
            assert s.state == sfp.STATE_RESETTING
        else:
            s.set_power.assert_not_called()
            assert s.state == sfp.STATE_NOT_PRESENT

    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set', mock.MagicMock(return_value=set()))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    def test_first_poll_in_resetting(self, mock_create_poll, mock_get_fd):
        c = chassis.Chassis()
        c.initialize_sfp()
        c._sfp_list[0].state = sfp.STATE_RESETTING
        mock_create_poll.return_value.poll.return_value = [(1, 10)]
        poll_files(mock_get_fd, ('hw_present', 'power_good'))
        make_poller(c)
        with mock.patch.object(ModuleDetectionFlow, 'on_event') as mock_on_event:
            assert run_cycle(c) == {'sfp': {}}
        mock_on_event.assert_not_called()

    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set', mock.MagicMock(return_value=set()))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    def test_first_presence_notification_after_asic_up_is_ignored(self, mock_create_poll, mock_get_fd):
        """The first read of a re-registered presence node is not a flap."""
        c = chassis.Chassis()
        c.initialize_sfp()
        port = c._sfp_list[0]
        port.state = STATE_SW_CONTROL
        c.module_host_mgmt_initializer.initialized_list = [True]
        c.module_host_mgmt_initializer.request_initialization = mock.Mock()
        monitor = FakeAsicMonitor()
        make_poller(c, monitor)
        poll_files(mock_get_fd, ('hw_present', 'power_good'))
        poll = mock_create_poll.return_value
        poll.poll.return_value = [(1, 10)]
        assert run_cycle(c) == {'sfp': {}}

        monitor.transitions = [(0, False)]
        poll.poll.return_value = []
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_REMOVED}

        monitor.transitions = [(0, True)]
        poll.poll.return_value = [(1, 10)]
        with mock.patch.object(c.module_host_mgmt_initializer, 'initialize', return_value=[port]):
            assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_INSERTED}
        assert next_batch(c) == {'sfp': {}}
        assert port.state == STATE_SW_CONTROL

    def test_is_dummy_event_in_resetting(self):
        s = mock.MagicMock()
        s.state = sfp.STATE_RESETTING
        assert ModuleDetectionFlow.is_dummy_event(s, 'hw_present', 1)
        assert not ModuleDetectionFlow.is_dummy_event(s, 'hw_present', 0)

    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set', mock.MagicMock(return_value=set()))
    @mock.patch('sonic_platform.sfp.SFP.get_fd')
    @mock.patch('select.poll')
    def test_firmware_control_error_recovery(self, mock_create_poll, mock_get_fd):
        """The recovery is reported as inserted, not as a removal and an insertion."""
        c = chassis.Chassis()
        c.initialize_sfp()
        s = c._sfp_list[0]
        s.state = sfp.STATE_FW_CONTROL
        s.get_error_info_from_sdk_error_type = mock.MagicMock(return_value=(sfp.SFP_STATUS_ERROR, 'error'))
        mock_create_poll.return_value.poll.return_value = [(1, 10)]
        files = poll_files(mock_get_fd, ('present', 'hw_present', 'power_good'))
        poller, _ = make_poller(c)

        assert run_cycle(c) == {'sfp': {}}
        files['present'].read.return_value = sfp.SFP_STATUS_ERROR
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_ERROR}
        files['present'].read.return_value = sfp.SFP_STATUS_INSERTED
        assert run_cycle(c)['sfp'] == {s.index: sfp.SFP_STATUS_INSERTED}
        assert next_batch(c) == {'sfp': {}}
        assert s.state == sfp.STATE_FW_CONTROL
        assert not poller._handler._deferred_inserts


class TestCpoFaultInterrupt:
    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.wait_sfp_ready_task.WaitSfpReadyTask.get_ready_set', mock.MagicMock(return_value=set()))
    @mock.patch('sonic_platform.module_sysfs.ModuleSysfsMixin.get_fd')
    @mock.patch('select.poll')
    @pytest.mark.parametrize('interrupt_value, should_enqueue', [('1', True), ('0', False)])
    def test_an_interrupt_is_forwarded_only_when_nonzero(
            self, mock_create_poll, mock_get_fd, interrupt_value, should_enqueue):
        c = chassis.Chassis()
        cpo_port = CpoPort(sfp_index=0, bank_id=0, oe_id=5, els_id=7)
        cpo_port.state = sfp.STATE_SW_CONTROL
        c._cpo_list = [cpo_port]
        c._sfp_list = []
        files = poll_files(mock_get_fd, ('hw_present', 'power_good', SFP_SYSFS_INTERRUPT))
        files[SFP_SYSFS_INTERRUPT].read.return_value = interrupt_value
        mock_create_poll.return_value.poll.return_value = [(3, 10)]
        poller, _ = make_poller(c)
        fixed_arrival = datetime(2026, 7, 8, 15, 5)

        with mock.patch('sonic_platform.fault_indication_task.FaultIndicationTask') as mock_task_cls, \
             mock.patch('sonic_platform.module_event.datetime') as mock_dt:
            mock_dt.now.return_value = fixed_arrival.replace(tzinfo=timezone.utc)
            poller.run_once(0)

            # Polling the interrupt node starts the task either way
            mock_task_cls.assert_called_once_with(c)
            mock_task_cls.return_value.start.assert_called_once_with()
            if should_enqueue:
                mock_task_cls.return_value.enqueue_interrupt.assert_called_once_with(cpo_port, fixed_arrival)
            else:
                mock_task_cls.return_value.enqueue_interrupt.assert_not_called()
        files[SFP_SYSFS_INTERRUPT].seek.assert_called_with(0)

    @one_sfp(host_mode=True)
    @mock.patch('sonic_platform.fault_indication_task.FaultIndicationTask')
    @mock.patch('sonic_platform.module_event.time.monotonic')
    @mock.patch('select.poll')
    @mock.patch('sonic_platform.cpo.CpoPort.get_fd')
    def test_late_interrupt_starts_task_without_another_module_event(
            self, mock_get_fd, mock_create_poll, mock_time, mock_task_cls):
        c = chassis.Chassis()
        cpo_port = CpoPort(sfp_index=0, bank_id=0, oe_id=0, els_id=0)
        cpo_port.state = STATE_SW_CONTROL
        c._cpo_list = [cpo_port]
        c._sfp_list = []
        files = poll_files(mock_get_fd, ('hw_present', 'power_good', SFP_SYSFS_INTERRUPT))
        interrupt = files.pop(SFP_SYSFS_INTERRUPT)
        mock_poll = mock_create_poll.return_value
        mock_poll.poll.return_value = []
        mock_time.return_value = 100
        poller, _ = make_poller(c)

        poller.run_once(0)
        assert poller._registry.has_node('hw_present')
        mock_task_cls.assert_not_called()

        files[SFP_SYSFS_INTERRUPT] = interrupt
        mock_time.return_value = 101
        poller.run_once(0)
        mock_task_cls.assert_called_once_with(c)
        mock_task_cls.return_value.start.assert_called_once_with()
        mock_task_cls.return_value.enqueue_interrupt.assert_not_called()

        mock_poll.poll.return_value = [(3, 10)]
        poller.run_once(0)
        mock_task_cls.return_value.enqueue_interrupt.assert_called_once()
        assert mock_task_cls.return_value.enqueue_interrupt.call_args.args[0] is cpo_port
        interrupt.read.return_value = '0'
        poller.run_once(0)
        mock_task_cls.return_value.enqueue_interrupt.assert_called_once()
        mock_task_cls.return_value.start.assert_called_once_with()

    @mock.patch('sonic_platform.fault_indication_task.FaultIndicationTask')
    def test_the_task_starts_once(self, mock_task_cls):
        forwarder = module_event.FaultInterruptForwarder('chassis')
        port = mock.MagicMock()
        for _ in range(2):
            forwarder.forward(module_event.NodeEvent(port, SFP_SYSFS_INTERRUPT, 1, False))
        mock_task_cls.assert_called_once_with('chassis')
        assert mock_task_cls.return_value.enqueue_interrupt.call_count == 2

    def test_no_task_before_anything_asks_for_one(self):
        assert module_event.FaultInterruptForwarder('chassis')._task is None


def make_cpo_chassis(monitor):
    """One ASIC: one OE of four banks (ports 1-4) and the service port (port 5)."""
    c = chassis.Chassis.__new__(chassis.Chassis)
    c.sfp_event = None
    banks = [CpoPort(sfp_index=i, bank_id=i, oe_id=0, els_id=0) for i in range(4)]
    c._cpo_port_map = {i: (0, 0, i) for i in range(4)}
    c._cpo_port_map_inited = True
    service = mock.MagicMock(spec=sfp.SFP)
    service.index = 5
    service.sdk_index = 1
    service.asic_id = 'asic0'
    service.get_asic_index.return_value = 0
    service.get_port_indices.return_value = [5]
    service.is_cpo.return_value = False
    c._cpo_list = banks + [None]
    c._sfp_list = [None] * 4 + [service]
    c.reinit_sfps = mock.MagicMock()
    c._module_event_observers = {key: module_event.ModuleEventObserver(key)
                                 for key in (module_event.SFP_KEY, module_event.CPO_KEY)}
    handler = mock.MagicMock(spec=module_event.ModuleModeHandler)
    handler.can_register.return_value = True
    handler.has_pending_work.return_value = False
    handler.next_work_at.return_value = None
    handler.finish_pending_work.return_value = []
    handler.on_asic_down.side_effect = lambda asic, ports: \
        module_event.ModuleModeHandler.on_asic_down(handler, asic, ports)
    recovering = []
    handler.on_asic_up.side_effect = lambda asic, ports: recovering.extend(ports)

    def prepare_modules():
        events = [module_event.ModuleEvent(port, sfp.SFP_STATUS_INSERTED, None) for port in recovering]
        recovering.clear()
        return events

    handler.prepare_modules.side_effect = prepare_modules
    registry = mock.MagicMock()
    registry.poll.return_value = []
    registry.has_node.return_value = False
    registry.next_read_at.return_value = None
    c._module_event_poller = module_event.ModuleEventPoller(
        c, handler, c._module_event_observers, monitor, registry=registry)
    return c, banks, service, registry, handler


class TestAsicTransitions:
    @pytest.mark.parametrize('incomplete', [False, True])
    def test_initial_down_invalidates_inventory_once(self, tmp_path, incomplete):
        ready = tmp_path / 'asic1_ready'
        monitor = module_event.AsicEventMonitor(1, ready_dir=str(tmp_path))
        c, banks, service, _, handler = make_cpo_chassis(monitor)
        try:
            if incomplete:
                ready.write_text('')
                assert run_cycle(c) == {'sfp': {}}
                handler.on_asic_down.assert_not_called()
            ready.write_text('0')
            assert run_cycle(c) == {'sfp': {5: '0'}, 'sfp_error': {}}
            assert next_batch(c, module_event.CPO_KEY) == {
                'elsfp': {1: '0', 2: '0', 3: '0', 4: '0'}, 'elsfp_error': {}}
            assert run_cycle(c) == {'sfp': {}}
            handler.on_asic_down.assert_called_once_with(0, [banks[0], service])
        finally:
            monitor.close()

    @pytest.mark.parametrize('deadline_during_cycle', [False, True])
    def test_read_error_backoff_respects_work_deadlines(self, monkeypatch, deadline_during_cycle):
        c, _, service, registry, handler = make_cpo_chassis(FakeAsicMonitor())
        monkeypatch.setattr(module_event.time, 'monotonic', lambda: 0)
        registry.poll.return_value = [1]
        registry.lookup.return_value = (service, mock.Mock(), 'present')
        registry.read.side_effect = OSError(errno.EIO, 'read failed')

        def finish_work(_removals):
            handler.next_work_at.return_value = 0.1
            return []

        if deadline_during_cycle:
            handler.finish_pending_work.side_effect = finish_work
        else:
            handler.next_work_at.return_value = 0.1

        with mock.patch.object(c._module_event_poller._shutdown_event, 'wait') as wait:
            assert run_cycle(c, timeout_ms=1000) == {'sfp': {}}
        registry.poll.assert_called_once_with(1000 if deadline_during_cycle else 100)
        wait.assert_called_once_with(0.1)

    def test_asic_removal_clears_error_for_the_same_index(self):
        c, _, service, _, _ = make_cpo_chassis(FakeAsicMonitor())
        alias = mock.Mock()
        alias.is_cpo.return_value = False
        alias.get_port_indices.return_value = [service.index]
        events = [module_event.ModuleEvent(alias, sfp.SFP_STATUS_ERROR, 'module fault')]
        asic_removals = [module_event.ModuleEvent(service, sfp.SFP_STATUS_REMOVED, None)]

        assert c._module_event_poller._deliver_module_events(events, asic_removals)
        assert next_batch(c) == {'sfp': {service.index: sfp.SFP_STATUS_REMOVED}, 'sfp_error': {}}

    def test_down_removes_every_port_and_its_nodes(self):
        monitor = FakeAsicMonitor()
        c, banks, service, registry, handler = make_cpo_chassis(monitor)
        del c.reinit_sfps  # Exercise the real cache invalidation on all four banks.
        for bank in banks:
            bank.oe._api = object()
            bank.elsfp._api = object()
        run_cycle(c)
        monitor.transitions = [(0, False)]

        assert run_cycle(c, module_event.CPO_KEY) == {
            'elsfp': {1: '0', 2: '0', 3: '0', 4: '0'}, 'elsfp_error': {}}
        assert next_batch(c) == {'sfp': {5: '0'}, 'sfp_error': {}}
        registry.unregister.assert_called_once_with([banks[0], service])
        handler.on_asic_down.assert_called_once_with(0, [banks[0], service])
        service.reinit.assert_called_once_with()
        assert all(bank.oe._api is None and bank.elsfp._api is None for bank in banks)

    @one_sfp(host_mode=False)
    @mock.patch('select.poll')
    def test_module_replaced_while_asic_down(self, mock_select, tmp_path):
        c = chassis.Chassis()
        port = c.get_sfp(1)
        page = tmp_path / sfp.SFP_PAGE0_PATH
        page.parent.mkdir(parents=True)
        page.write_bytes(b'\x11')
        port.get_fd = mock.Mock()
        poll_files(port.get_fd, ('present',))
        port.get_module_status = mock.Mock(return_value=sfp.SFP_STATUS_INSERTED)
        port.is_eeprom_readable = mock.Mock(return_value=True)
        _, monitor = make_poller(c)
        mock_select.return_value.poll.return_value = []
        run_cycle(c)
        assert port._get_sfp_type_str(tmp_path) == sfp.SFP_TYPE_SFF8636
        port._xcvr_api = object()

        monitor.transitions = [(0, False)]
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_REMOVED}
        assert port._xcvr_api is None
        page.write_bytes(b'\x18')
        poll_files(port.get_fd, ('present',))
        monitor.transitions = [(0, True)]
        assert run_cycle(c)['sfp'] == {port.index: sfp.SFP_STATUS_INSERTED}
        assert port._get_sfp_type_str(tmp_path) == sfp.SFP_TYPE_CMIS

    def test_up_reports_the_handler_module_events_and_registers_its_nodes(self):
        monitor = FakeAsicMonitor()
        c, banks, service, registry, _ = make_cpo_chassis(monitor)
        run_cycle(c)
        monitor.transitions = [(0, False)]
        run_cycle(c)
        next_batch(c, module_event.CPO_KEY)
        registry.schedule_registration.reset_mock()
        monitor.transitions = [(0, True)]

        assert run_cycle(c)['sfp'] == {5: '1'}
        assert next_batch(c, module_event.CPO_KEY)['elsfp'] == {1: '1', 2: '1', 3: '1', 4: '1'}
        registry.schedule_registration.assert_called_once_with([banks[0], service])

    @pytest.mark.parametrize('stays_ready', [True, False])
    def test_post_poll_asic_up_defers_registration(self, stays_ready):
        monitor = FakeAsicMonitor()
        c, banks, service, registry, handler = make_cpo_chassis(monitor)
        run_cycle(c)
        registry.reset_mock()
        monitor.transitions = [(0, False)]

        def asic_recovers_during_poll(timeout):
            monitor.transitions = [(0, True)]
            return []

        registry.poll.side_effect = asic_recovers_during_poll
        assert run_cycle(c)['sfp'] == {5: '0'}
        assert next_batch(c) == {'sfp': {}}
        handler.on_asic_up.assert_called_once_with(0, [banks[0], service])
        registry.schedule_registration.assert_not_called()
        registry.poll.side_effect = None
        if stays_ready:
            assert run_cycle(c)['sfp'] == {5: '1'}
            registry.schedule_registration.assert_called_once_with([banks[0], service])
            registry.assert_has_calls([
                mock.call.schedule_registration([banks[0], service]),
                mock.call.reconcile(c._module_event_poller._can_register, handler),
            ])
        else:
            monitor.transitions = [(0, False)]
            # No insertion was reported between the two down transitions.
            assert run_cycle(c) == {'sfp': {}}
            assert handler.on_asic_down.call_count == 2
            registry.schedule_registration.assert_not_called()
        handler.on_asic_up.assert_called_once_with(0, [banks[0], service])

    def test_latest_module_status_replaces_preparation_event(self):
        c, _, service, registry, handler = make_cpo_chassis(FakeAsicMonitor())
        run_cycle(c)
        handler.prepare_modules.side_effect = None
        handler.prepare_modules.return_value = [module_event.ModuleEvent(service, '2', 'old error')]
        registry.poll.return_value = [7]
        registry.lookup.return_value = (service, None, 'present')
        registry.read.return_value = module_event.NodeEvent(service, 'present', 0, False)
        handler.handle.return_value = [module_event.ModuleEvent(service, sfp.SFP_STATUS_REMOVED, None)]
        handler.finish_pending_work.return_value = [module_event.ModuleEvent(service, None, None)]
        registry.schedule_registration.reset_mock()

        assert run_cycle(c) == {'sfp': {5: '0'}, 'sfp_error': {}}
        assert next_batch(c) == {'sfp': {}}
        registry.schedule_registration.assert_called_once_with([service])

    def test_post_poll_asic_down_replaces_preparation_event(self):
        monitor = FakeAsicMonitor()
        c, banks, service, registry, handler = make_cpo_chassis(monitor)
        run_cycle(c)
        handler.prepare_modules.side_effect = None
        handler.prepare_modules.return_value = [module_event.ModuleEvent(service, sfp.SFP_STATUS_INSERTED, None)]

        def asic_goes_down_during_poll(timeout):
            monitor.transitions = [(0, False)]
            return [7]

        registry.lookup.side_effect = lambda _: None if registry.unregister.called else (service, None, 'present')
        registry.poll.side_effect = asic_goes_down_during_poll
        with mock.patch.object(monitor, 'read_transitions', wraps=monitor.read_transitions) as read:
            assert run_cycle(c) == {'sfp': {5: '0'}, 'sfp_error': {}}
            assert read.call_count == 2
        assert next_batch(c) == {'sfp': {}}
        registry.read.assert_not_called()
        handler.finish_pending_work.assert_called_with({banks[0], service})

    def test_lost_nodes_reopen_only_affected_modules(self):
        monitor = FakeAsicMonitor()
        c, banks, service, registry, handler = make_cpo_chassis(monitor)
        run_cycle(c)
        registry.poll.return_value = [7, 8, 9]
        registry.lookup.side_effect = [(service, None, 'present'), (banks[0], None, 'present'),
                                       (banks[0], None, 'power_good')]
        registry.read.side_effect = OSError(errno.ENODEV, 'No such device')
        assert run_cycle(c)['sfp'] == {5: '0'}
        assert next_batch(c, module_event.CPO_KEY)['elsfp'] == {1: '0', 2: '0', 3: '0', 4: '0'}
        assert next_batch(c) == {'sfp': {}}
        assert next_batch(c, module_event.CPO_KEY) == {'elsfp': {}}
        affected = {service, banks[0]}
        registry.unregister.assert_called_once_with(affected)
        handler.on_nodes_lost.assert_called_once_with(affected)
        registry.schedule_registration.assert_called_with(affected)
        assert registry.read.call_count == 2
        handler.on_asic_down.assert_not_called()
        assert monitor.is_ready(0)

    @pytest.mark.parametrize('order', [[7, 8], [8, 7]])
    def test_lost_node_preserves_sibling_and_discards_stale_work(self, order):
        c, banks, service, registry, handler = make_cpo_chassis(FakeAsicMonitor())
        run_cycle(c)
        registry.poll.return_value = order
        registry.lookup.side_effect = lambda fd: (service if fd == 7 else banks[0], None, 'present')

        def read(fd):
            if fd == 7:
                raise OSError(errno.ENODEV, 'No such device')
            return module_event.NodeEvent(banks[0], 'present', 1, False)

        registry.read.side_effect = read
        handler.prepare_modules.side_effect = lambda: [module_event.ModuleEvent(service, '1', None)]
        handler.handle.return_value = [module_event.ModuleEvent(banks[0], '1', None)]
        assert run_cycle(c)['sfp'] == {5: '0'}
        assert next_batch(c, module_event.CPO_KEY)['elsfp'] == dict.fromkeys(range(1, 5), '1')
        assert next_batch(c) == {'sfp': {}}
        registry.unregister.assert_called_once_with({service})
        handler.on_nodes_lost.assert_called_once_with({service})
        handler.on_asic_down.assert_not_called()
        c.reinit_sfps.assert_called_once_with({5: '0'})

    def test_stale_optional_interrupt_does_not_remove_module(self):
        c, banks, _, registry, handler = make_cpo_chassis(FakeAsicMonitor())
        run_cycle(c)
        registry.poll.return_value = [7]
        registry.lookup.return_value = (banks[0], None, SFP_SYSFS_INTERRUPT)
        registry.read.side_effect = OSError(errno.ENODEV, 'No such device')
        assert run_cycle(c) == {'sfp': {}}
        assert next_batch(c, module_event.CPO_KEY) == {'elsfp': {}}
        registry.retire_interrupt.assert_called_once_with(7)
        handler.on_nodes_lost.assert_not_called()
        handler.on_asic_down.assert_not_called()

    def test_a_module_change_schedules_a_refresh_for_the_next_cycle(self):
        monitor = FakeAsicMonitor()
        c, _, service, registry, handler = make_cpo_chassis(monitor)
        run_cycle(c)
        registry.schedule_registration.reset_mock()
        handler.finish_pending_work.return_value = [module_event.ModuleEvent(service, sfp.SFP_STATUS_INSERTED, None)]

        assert run_cycle(c)['sfp'] == {5: '1'}
        registry.schedule_registration.assert_called_once_with([service])
        registry.refresh.assert_not_called()

    def test_no_transition_no_event(self):
        c, _, _, _, _ = make_cpo_chassis(FakeAsicMonitor())
        assert run_cycle(c) == {'sfp': {}}
        assert next_batch(c, module_event.CPO_KEY) == {'elsfp': {}}


class TestFirmwareMgmtHandlerRegistration:
    """Legacy reports a module when its nodes register, so that nodes that
    appear after the ASIC readiness still produce an event."""

    @staticmethod
    def _port(status):
        port = mock.MagicMock(sdk_index=3)
        port.get_module_status.return_value = status
        port.get_port_indices.side_effect = lambda: [port.index]
        port.is_cpo.return_value = False
        return port

    @pytest.mark.parametrize('restart', [False, True])
    def test_snapshot_waits_for_eeprom_without_blocking_other_ports(self, monkeypatch, restart):
        now = mock.Mock(return_value=100.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        busy, ready = self._port('1'), self._port('1')
        busy.is_eeprom_readable.return_value = False
        if restart:
            handler.on_poller_restart([busy, ready])
        else:
            handler.on_asic_up(0, [busy, ready])
        assert handler.on_registered(busy) and handler.on_registered(ready)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(ready, '1', None)]
        for first in (True, False):
            assert handler.handle(module_event.NodeEvent(busy, 'present', 1, first)) == []
        assert handler.finish_pending_work() == []
        busy.is_eeprom_readable.assert_called_once_with()
        assert handler.next_work_at() == 100.0 + module_event.EEPROM_READY_POLL_INTERVAL_SECONDS
        now.return_value += module_event.EEPROM_READY_TIMEOUT_SECS
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() > now.return_value
        busy.is_eeprom_readable.return_value = True
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(busy, '1', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('first_poll', [True, False])
    def test_insertion_after_registration_waits_for_eeprom(self, monkeypatch, first_poll):
        now = mock.Mock(return_value=100.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('0')
        handler.on_asic_up(0, [port])
        assert handler.on_registered(port)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '0', None)]
        if not first_poll:
            assert handler.handle(module_event.NodeEvent(port, 'present', 0, True)) == []

        port.is_eeprom_readable.return_value = False
        port.get_module_status.return_value = '1'
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, first_poll)) == []
        assert handler.finish_pending_work() == []
        port.is_eeprom_readable.assert_called_once_with()
        assert handler.next_work_at() == 100.0 + module_event.EEPROM_READY_POLL_INTERVAL_SECONDS

        # No more node notifications arrive once the EEPROM becomes readable.
        port.is_eeprom_readable.return_value = True
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    def test_deferred_reinsertion_waits_for_eeprom(self, monkeypatch):
        now = mock.Mock(return_value=100.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('1')
        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []

        # A rapid unplug and replug leaves the status at inserted.
        port.is_eeprom_readable.return_value = False
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, False)) == [
            module_event.ModuleEvent(port, '0', None)]
        assert handler.finish_pending_work({port}) == []
        assert handler.finish_pending_work() == []
        port.is_eeprom_readable.assert_called_once_with()
        assert handler.next_work_at() == 100.0 + module_event.EEPROM_READY_POLL_INTERVAL_SECONDS

        port.is_eeprom_readable.return_value = True
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('asic_down', [False, True])
    def test_removal_cancels_unpublished_insertion(self, asic_down):
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('1')
        port.is_eeprom_readable.return_value = False
        handler.on_asic_up(0, [port])
        assert handler.on_registered(port)
        assert handler.next_work_at() is not None
        if asic_down:
            events = handler.on_asic_down(0, [port])
        else:
            port.get_module_status.return_value = '0'
            events = handler.handle(module_event.NodeEvent(port, 'present', 0, True))
        assert events == [module_event.ModuleEvent(port, '0', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    def test_status_retry_takes_precedence_over_pending_snapshot(self, monkeypatch):
        now = mock.Mock(return_value=10.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('1')
        port.is_eeprom_readable.return_value = False
        handler.on_asic_up(0, [port])
        assert handler.on_registered(port)
        eeprom_check = handler.next_work_at()
        port.get_module_status.side_effect = [OSError(errno.EIO, 'busy'), '0']
        assert handler.handle(module_event.NodeEvent(port, 'present', 0, True)) == []
        now.return_value = eeprom_check
        port.is_eeprom_readable.return_value = True
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() > eeprom_check
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '0', None)]
        assert handler.next_work_at() is None

    @pytest.mark.parametrize('sibling_present', [False, True])
    def test_cpo_registration_reconciles_all_banks(self, sibling_present):
        c, banks, _, _, _ = make_cpo_chassis(FakeAsicMonitor())
        handler = module_event.FirmwareMgmtHandler(c)
        owner = banks[0]
        owner.get_module_status = lambda: '1'
        owner.is_eeprom_readable = lambda: True
        for bank in banks:
            bank._record_startup_presence(sibling_present if bank.bank_id == 2 else True)
        assert handler.on_registered(owner)
        assert handler.handle(module_event.NodeEvent(owner, 'present', 1, True)) == []
        events = handler.finish_pending_work()
        expected = {} if sibling_present else {'elsfp': [module_event.PortEvent((1, 2, 3, 4), '1', None)]}
        assert module_event.ModuleEventRouter().route(events) == expected
        assert all(bank.take_startup_presence() is None for bank in banks)
        assert handler.on_registered(owner)
        assert handler.finish_pending_work() == []

    def test_rj45_recovery_does_not_wait_for_module_eeprom(self):
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = sfp.RJ45Port(0)
        port.get_module_status = lambda: '1'
        handler.on_asic_up(0, [port])
        assert handler.on_registered(port)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.next_work_at() is None

    def test_asic_up_reports_each_port_when_it_registers(self):
        handler = module_event.FirmwareMgmtHandler(mock.MagicMock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        assert handler.on_asic_up(0, [port]) is None
        assert handler.finish_pending_work() == []          # nodes not registered yet
        handler.on_registered(port)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, sfp.SFP_STATUS_INSERTED, None)]
        assert handler.finish_pending_work() == []

    def test_the_first_poll_after_registration_is_still_the_dummy_event(self):
        handler = module_event.FirmwareMgmtHandler(mock.MagicMock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        handler.on_asic_up(0, [port])
        handler.on_registered(port)
        handler.finish_pending_work()
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []

    def test_startup_absence_reports_a_module_that_registers_in_error(self):
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port(sfp.SFP_STATUS_ERROR)
        port.take_startup_presence.return_value = False
        port.get_error_info_from_sdk_error_type.return_value = ('3', 'module error')

        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 2, True)) == []
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '3', 'module error')]
        assert handler.finish_pending_work() == []

    def test_a_status_changed_while_the_nodes_were_gone_is_reported(self):
        handler = module_event.FirmwareMgmtHandler(mock.MagicMock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        handler.on_registered(port)
        assert handler.finish_pending_work() == []          # the first registration reports nothing
        handler.on_registered(port)             # registered again, same status
        assert handler.finish_pending_work() == []
        port.get_module_status.return_value = sfp.SFP_STATUS_REMOVED
        handler.on_registered(port)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]

    def test_the_driver_wait_runs_only_at_start(self):
        c = mock.MagicMock()
        handler = module_event.FirmwareMgmtHandler(c)
        handler.prepare_modules()
        handler.prepare_modules()
        assert c.sfp_wait_ready_and_initialize_legacy.call_count == 1
        handler.on_asic_down(0, [])
        handler.prepare_modules()
        assert c.sfp_wait_ready_and_initialize_legacy.call_count == 1
        handler.on_asic_up(0, [])
        handler.prepare_modules()
        handler.prepare_modules()
        c.sfp_wait_ready_and_initialize_legacy.assert_called_once_with()

    @mock.patch('select.poll')
    @mock.patch('sonic_platform.module_event.time.monotonic')
    def test_healthy_asic_reports_events_while_recovering_asic_retries(
            self, mock_time, mock_select, tmp_path, monkeypatch):
        """The poller keeps serving a healthy ASIC while another ASIC's nodes return."""
        c = chassis.Chassis.__new__(chassis.Chassis)
        c.sfp_event = None
        c.initialize_sfp = mock.Mock()
        c.reinit_sfps = mock.Mock()
        ready_file = tmp_path / 'sfp_ready'
        ready_file.touch()
        c.get_sfp_ready_file = lambda: str(ready_file)
        recovering = self._port(sfp.SFP_STATUS_INSERTED)
        recovering.index, recovering.asic_id = 1, 'asic0'
        recovering.get_asic_index.return_value = 0
        healthy = self._port(sfp.SFP_STATUS_INSERTED)
        healthy.index, healthy.asic_id = 2, 'asic1'
        healthy.get_asic_index.return_value = 1
        for port in (recovering, healthy):
            port.get_fd.return_value.fileno.return_value = port.index
            port.get_fd.return_value.read.return_value = '1'
        c.get_sfp_list_for_polling = lambda: [recovering, healthy]
        c._module_event_observers = {module_event.SFP_KEY: module_event.ModuleEventObserver(module_event.SFP_KEY)}
        monitor = FakeAsicMonitor(asic_count=2)
        c._module_event_poller = module_event.ModuleEventPoller(
            c, module_event.FirmwareMgmtHandler(c), c._module_event_observers, monitor)
        mock_time.return_value = 100
        mock_poll = mock_select.return_value
        mock_poll.poll.return_value = [(1, 10), (2, 10)]
        assert run_cycle(c) == {'sfp': {}}

        monitor.transitions = [(0, False)]
        mock_poll.poll.return_value = []
        assert run_cycle(c)['sfp'] == {1: sfp.SFP_STATUS_REMOVED}
        ready_file.unlink()
        recovering.get_fd.return_value = None
        monitor.transitions = [(0, True)]
        healthy.get_module_status.return_value = sfp.SFP_STATUS_REMOVED
        mock_poll.poll.return_value = [(2, 10)]
        monkeypatch.setattr(DeviceDataManager, 'wait_sysfs_ready',
                            mock.Mock(side_effect=AssertionError('recovery waited for every module')))
        assert run_cycle(c)['sfp'] == {2: sfp.SFP_STATUS_REMOVED}

        # The presence node returns before status. Retry the incomplete registration.
        early_fd = mock.MagicMock()
        early_fd.fileno.return_value = 3
        recovering.get_fd.return_value = early_fd
        recovering.get_module_status.side_effect = KeyError(0)
        mock_time.return_value = 101
        healthy.get_module_status.return_value = sfp.SFP_STATUS_INSERTED
        assert run_cycle(c)['sfp'] == {2: sfp.SFP_STATUS_INSERTED}
        early_fd.close.assert_called_once_with()

        recovered_fd = mock.MagicMock()
        recovered_fd.fileno.return_value = 4
        recovering.get_fd.return_value = recovered_fd
        recovering.get_module_status.side_effect = None
        mock_time.return_value = 103
        mock_poll.poll.return_value = []
        assert run_cycle(c, timeout_ms=1000)['sfp'] == {1: sfp.SFP_STATUS_INSERTED}
        mock_poll.poll.assert_called_with(0)
        assert next_batch(c) == {'sfp': {}}

    def test_a_newer_status_drops_the_registration_status(self):
        """The module was removed after its nodes registered: the status read
        at registration is not reported after the removal."""
        handler = module_event.FirmwareMgmtHandler(mock.MagicMock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        handler.on_asic_up(0, [port])
        handler.on_registered(port)
        port.get_module_status.return_value = sfp.SFP_STATUS_REMOVED
        assert handler.handle(module_event.NodeEvent(port, 'present', 0, True)) == \
            [module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert handler.finish_pending_work() == []

    def test_asic_down_drops_what_is_not_reported_yet(self):
        handler = module_event.FirmwareMgmtHandler(mock.MagicMock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        handler.on_asic_up(0, [port])
        handler.on_registered(port)
        assert handler.on_asic_down(0, [port]) == [module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('initial_error', [False, True])
    def test_present_precedes_status_after_asic_recovery(self, monkeypatch, initial_error):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('0')
        handler.on_asic_up(0, [port])
        assert handler.on_registered(port)
        if initial_error:
            port.get_module_status.side_effect = [OSError(errno.EIO, 'busy'), '0']
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '0', None)]
        assert handler.next_work_at() == 101
        now.return_value = 101
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() == 103

        # The SDK updates status without notifying present again.
        port.get_module_status.side_effect = None
        port.get_module_status.return_value = '1'
        port.is_eeprom_readable.return_value = False
        now.return_value = 103
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() == 103 + module_event.EEPROM_READY_POLL_INTERVAL_SECONDS
        port.is_eeprom_readable.return_value = True
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('change', ['unplug', 'insert', 'error', 'asic_down'])
    def test_new_event_supersedes_lagging_status(self, monkeypatch, change):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port('0')
        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []
        assert handler.next_work_at() == 101
        if change == 'asic_down':
            events = handler.on_asic_down(0, [port])
            expected = ('0', None)
        else:
            value = {'unplug': 0, 'insert': 1, 'error': 2}[change]
            port.get_module_status.return_value = str(value)
            port.get_error_info_from_sdk_error_type.return_value = ('3', 'module error')
            events = handler.handle(module_event.NodeEvent(port, 'present', value, False))
            expected = ('3', 'module error') if change == 'error' else (str(value), None)
        assert events == [module_event.ModuleEvent(port, *expected)]
        assert handler.next_work_at() is None
        now.return_value = 102
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('error', [KeyError(0), OSError(errno.EIO, 'status unreadable')])
    def test_status_read_retries_without_another_notification(self, error, monkeypatch):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []
        port.get_module_status.side_effect = [error, sfp.SFP_STATUS_REMOVED]

        assert handler.handle(module_event.NodeEvent(port, 'present', 0, False)) == []
        assert handler.next_work_at() == 101
        assert handler.finish_pending_work() == []
        now.return_value = 101
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert handler.next_work_at() is None

    def test_fresh_notification_reads_status_during_retry_backoff(self, monkeypatch):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []
        port.get_module_status.reset_mock()
        port.get_module_status.side_effect = [KeyError(0), OSError(errno.EIO, 'status unreadable'),
                                              sfp.SFP_STATUS_REMOVED]

        assert handler.handle(module_event.NodeEvent(port, 'present', 2, False)) == []
        assert handler.next_work_at() == 101
        now.return_value = 100.25
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, False)) == []
        assert handler.next_work_at() == 102.25
        now.return_value = 101
        assert handler.finish_pending_work() == []
        assert port.get_module_status.call_count == 2

        assert handler.handle(module_event.NodeEvent(port, 'present', 0, False)) == [
            module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    @pytest.mark.parametrize('replug_wakeup', [False, True])
    def test_a_failed_deferred_insertion_is_retried(self, monkeypatch, replug_wakeup):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler = module_event.FirmwareMgmtHandler(mock.Mock())
        port = self._port(sfp.SFP_STATUS_INSERTED)
        assert handler.on_registered(port)
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, True)) == []
        assert handler.handle(module_event.NodeEvent(port, 'present', 1, False)) == [
            module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert handler.finish_pending_work({port}) == []
        port.get_module_status.side_effect = [KeyError(0), sfp.SFP_STATUS_INSERTED]
        assert handler.finish_pending_work() == []
        if replug_wakeup:
            now.return_value = 100.25
            events = handler.handle(module_event.NodeEvent(port, 'present', 1, False))
        else:
            now.return_value = 101
            events = handler.finish_pending_work()
        assert events == [module_event.ModuleEvent(port, sfp.SFP_STATUS_INSERTED, None)]
        assert handler.next_work_at() is None
        now.return_value = 102
        assert handler.finish_pending_work() == []


class TestHostHandlerAsicReadiness:
    """The handler owns the module readiness of an ASIC: an ASIC that goes
    down or comes up is initialized again, and only the initializer marks
    it initialized."""

    @staticmethod
    def _handler():
        c = mock.MagicMock()
        initializer = c.module_host_mgmt_initializer
        initializer.initialized_list = [True]
        initializer.initialize.return_value = []
        initializer.is_port_initialized.side_effect = lambda port: initializer.initialized_list[port.get_asic_index()]
        initializer.can_register.side_effect = initializer.is_port_initialized
        initializer.request_initialization.side_effect = lambda asic: initializer.initialized_list.__setitem__(asic, False)
        return module_event.SoftwareMgmtHandler(c, lambda asic: True), initializer

    def test_unknown_node_preserves_pending_power_retry(self):
        handler, _ = self._handler()
        port = mock.Mock()
        handler._power_retries[port] = (10, {})
        with mock.patch.object(ModuleDetectionFlow, 'on_event') as on_event:
            assert handler.handle(module_event.NodeEvent(port, 'other', 1, False)) == []
            on_event.assert_not_called()
        assert handler._power_retries[port] == (10, {})

    @pytest.mark.parametrize('offset, error', [(2, errno.EBUSY), (201, errno.EIO)])
    def test_busy_eeprom_yields_to_healthy_module(self, monkeypatch, offset, error):
        handler, _ = self._handler()
        busy = CpoPort(0, 0, 0, 0)
        healthy = CpoPort(4, 0, 1, 1)
        task = mock.Mock()
        task.get_ready_set.side_effect = [{busy.sdk_index, healthy.sdk_index}] + [set()] * 6
        monkeypatch.setattr(ModuleDetectionFlow, 'get_wait_ready_task', lambda: task)
        handler._chassis.get_sfp_list_for_polling.return_value = [busy, healthy]
        now = mock.Mock(return_value=100.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        sleep = mock.Mock()
        monkeypatch.setattr(module_event.time, 'sleep', sleep)

        def read(start, size, log_on_error=True):
            return bytearray({0: 0x18, 2: 0x45, 212: 1}.get(i, 0) for i in range(start, start + size)), None

        failures = []

        def busy_read(start, size, log_on_error=True):
            if start == offset and len(failures) < 4:
                failures.append(now())
                return None, error
            return read(start, size)

        for port in (busy, healthy):
            port.state = STATE_RESETTING
            port.get_hw_present = lambda: True
            port.get_power_good = lambda: True
            port.get_power_limit = lambda: 100
            port.update_i2c_frequency = mock.Mock()
            port.disable_tx_for_sff_optics = mock.Mock()
        monkeypatch.setattr(busy.oe, '_read_eeprom', busy_read)
        monkeypatch.setattr(healthy.oe, '_read_eeprom', read)
        assert handler.finish_pending_work() == [module_event.ModuleEvent(healthy, '1', None)]
        assert handler.finish_pending_work() == []
        assert len(failures) == 1
        for attempt in range(4):
            assert handler.next_work_at() == pytest.approx(now.return_value + 0.1)
            now.return_value = handler.next_work_at()
            events = handler.finish_pending_work()
            assert events == ([] if attempt < 3 else [module_event.ModuleEvent(busy, '1', None)])
        assert handler.next_work_at() is None
        assert busy.state == healthy.state == STATE_SW_CONTROL
        sleep.assert_not_called()

    @pytest.mark.parametrize('asic_down', [False, True])
    def test_removal_cancels_busy_power_check(self, monkeypatch, asic_down):
        handler, _ = self._handler()
        port = CpoPort(0, 0, 0, 0)
        port.state = STATE_RESETTING
        port.get_power_good = lambda: True
        port.oe._read_eeprom = mock.Mock(return_value=(None, errno.EBUSY))
        task = mock.Mock()
        task.get_ready_set.side_effect = [{port.sdk_index}, set()]
        monkeypatch.setattr(ModuleDetectionFlow, 'get_wait_ready_task', lambda: task)
        handler._chassis.get_sfp_list_for_polling.return_value = [port]
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() is not None
        assert handler.handle(module_event.NodeEvent(port, 'hw_present', 1, True)) == []
        if asic_down:
            events = handler.on_asic_down(0, [port])
        else:
            events = handler.handle(module_event.NodeEvent(port, 'hw_present', 0, False))
        assert events == [module_event.ModuleEvent(port, '0', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []
        assert port.oe._read_eeprom.call_count == 1

    def test_down_cancels_the_reset_waits(self):
        handler, initializer = self._handler()
        port = mock.MagicMock(sdk_index=3)
        wait_ready_task = mock.MagicMock()
        with mock.patch.object(ModuleDetectionFlow, 'get_wait_ready_task', return_value=wait_ready_task):
            module_events = handler.on_asic_down(0, [port])
        wait_ready_task.cancel_wait.assert_called_once_with(3)
        initializer.request_initialization.assert_called_once_with(0)
        assert module_events == [module_event.ModuleEvent(port, '0', None)]

    def test_up_requests_initialization(self):
        handler, initializer = self._handler()
        port = mock.MagicMock()
        assert handler.on_asic_up(0, [port]) is None
        initializer.request_initialization.assert_called_once_with(0)

    def test_up_reports_each_module_once_initialized(self):
        """An ASIC that comes up with an empty cage reports only the modules
        that are present, after the initialization."""
        handler, initializer = self._handler()
        present = mock.MagicMock(index=1, state=STATE_SW_CONTROL)
        present.get_change_event_status.return_value = sfp.SFP_STATUS_INSERTED
        present.get_asic_index.return_value = 0
        empty = mock.MagicMock(index=2, state=STATE_NOT_PRESENT)
        empty.get_change_event_status.return_value = sfp.SFP_STATUS_REMOVED
        empty.get_asic_index.return_value = 0
        resetting = mock.MagicMock(index=3, state=STATE_RESETTING)
        handler.on_asic_up(0, [present, empty, resetting])
        assert not handler.can_register(present)

        # the module sysfs of the ASIC is not ready yet: nothing waits for it
        initializer.initialized_list = [False]
        assert handler.prepare_modules() == []
        initializer.initialize.assert_called_with(handler._chassis, wait=False, is_asic_ready=handler._is_asic_ready_fn)
        assert not handler.can_register(present)

        initializer.initialized_list = [True]
        initializer.initialize.side_effect = [[present, empty, resetting], []]
        assert handler.prepare_modules() == [module_event.ModuleEvent(present, sfp.SFP_STATUS_INSERTED, None)]
        assert handler.can_register(present)
        assert handler.prepare_modules() == []
        initializer.initialize.assert_called_with(handler._chassis, wait=False, is_asic_ready=handler._is_asic_ready_fn)

    def test_down_stops_the_recovery(self):
        handler, initializer = self._handler()
        port = mock.MagicMock()
        port.get_asic_index.return_value = 0
        handler.on_asic_up(0, [port])
        with mock.patch.object(ModuleDetectionFlow, 'get_wait_ready_task', return_value=mock.MagicMock()):
            handler.on_asic_down(0, [port])
        assert not handler.can_register(port)
        assert handler.prepare_modules() == []

    def test_always_firmware_controlled_port_reports_the_second_unplug(self):
        handler, _ = self._handler()
        port = sfp.SFP(0)
        port.state = STATE_FCP_PRESENT
        port.is_eeprom_readable = mock.Mock(return_value=True)

        for value, state in ((0, STATE_FCP_NOT_PRESENT), (1, STATE_FCP_PRESENT), (0, STATE_FCP_NOT_PRESENT)):
            events = handler.handle(module_event.NodeEvent(port, 'present', value, False))
            assert events == [module_event.ModuleEvent(port, str(value), None)]
            assert port.state == state

    @pytest.mark.parametrize('error_status', ['3', '129'])
    def test_firmware_control_error_insertion_does_not_hide_unplug(self, error_status):
        handler, _ = self._handler()
        port = sfp.SFP(0)
        port.state = STATE_FCP_NOT_PRESENT
        port.get_error_info_from_sdk_error_type = mock.Mock(return_value=(error_status, 'module fault'))

        assert handler.handle(module_event.NodeEvent(port, 'present', 0, True)) == []
        assert handler.handle(module_event.NodeEvent(port, 'present', 2, False)) == [
            module_event.ModuleEvent(port, error_status, 'module fault')]
        assert port.state == STATE_FCP_PRESENT
        assert handler.handle(module_event.NodeEvent(port, 'present', 0, False)) == [
            module_event.ModuleEvent(port, sfp.SFP_STATUS_REMOVED, None)]
        assert port.state == STATE_FCP_NOT_PRESENT

    @pytest.mark.parametrize('presence', [0, 1])
    def test_poller_restart_reconciles_presence_without_restarting_mdf(self, presence):
        handler, initializer = self._handler()
        port = sfp.SFP(0)
        port.state = STATE_SW_CONTROL
        handler.on_poller_restart([port])

        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            notification = module_event.NodeEvent(port, 'hw_present', presence, True)
            assert handler.handle(notification) == [module_event.ModuleEvent(port, str(presence), None)]
            start.assert_not_called()
        initializer.request_initialization.assert_not_called()
        assert port.state == (STATE_SW_CONTROL if presence else STATE_NOT_PRESENT)

    def test_poller_restart_recovers_a_lost_reset_completion(self):
        handler, _ = self._handler()
        port = sfp.SFP(0)
        port.state = STATE_RESETTING
        handler.on_poller_restart([port])
        with mock.patch.object(ModuleDetectionFlow, 'get_wait_ready_task') as get_wait_task:
            notification = module_event.NodeEvent(port, 'hw_present', 1, True)
            assert handler.handle(notification) == []
            wait_task = get_wait_task.return_value
            wait_task.cancel_wait.assert_called_once_with(port.sdk_index)
            wait_task.schedule_wait.assert_called_once_with(port.sdk_index)
        assert port.state == STATE_RESETTING

    @pytest.mark.parametrize('state', [sfp.STATE_FW_CONTROL, STATE_FCP_NOT_PRESENT])
    def test_host_insertion_preserves_eeprom_wait(self, monkeypatch, state):
        now = mock.Mock(return_value=100.0)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler, _ = self._handler()
        port = sfp.SFP(0)
        port.state = state
        port.is_eeprom_readable = mock.Mock(return_value=False)
        task = mock.Mock()
        task.get_ready_set.return_value = set()
        monkeypatch.setattr(ModuleDetectionFlow, 'get_wait_ready_task', lambda: task)

        if state == sfp.STATE_FW_CONTROL:
            handler._get_stable_module_events(port)
        else:
            handler.handle(module_event.NodeEvent(port, 'present', 1, True))
        deadline = handler.next_work_at()
        assert deadline == pytest.approx(100.1)
        now.return_value = 100.05
        events = handler.handle(module_event.NodeEvent(port, 'present', 1, False))
        assert not [event for event in events if event.status is not None]
        assert handler.next_work_at() == deadline
        port.is_eeprom_readable.assert_called_once_with()

        now.return_value = 102.0
        assert handler.finish_pending_work() == []
        assert handler.next_work_at() > now.return_value
        port.is_eeprom_readable.return_value = True
        now.return_value = handler.next_work_at()
        assert handler.finish_pending_work() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.next_work_at() is None
        assert handler.finish_pending_work() == []

    def test_unreadable_eeproms_do_not_delay_other_ports(self, monkeypatch):
        now = mock.Mock(return_value=100)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        handler, _ = self._handler()
        slow_ports = [mock.Mock(sdk_index=index, state=sfp.STATE_FW_CONTROL) for index in (5, 6)]
        healthy = mock.Mock(sdk_index=10, state=STATE_SW_CONTROL)
        for port in slow_ports + [healthy]:
            port.get_asic_index.return_value = 0
            port.get_change_event_status.return_value = sfp.SFP_STATUS_INSERTED
        for port in slow_ports:
            port.is_eeprom_readable.return_value = False
        task = mock.Mock()
        task.get_ready_set.return_value = set()
        blocking_wait = mock.Mock(side_effect=AssertionError('poller waited for EEPROM'))
        with mock.patch.object(ModuleDetectionFlow, 'get_wait_ready_task', return_value=task), \
                mock.patch.object(ModuleDetectionFlow, 'wait_sfp_eeprom_ready', blocking_wait):
            first, second = slow_ports
            assert handler._get_stable_module_events(first) == [module_event.ModuleEvent(first, None, None)]
            assert handler._get_stable_module_events(second) == [module_event.ModuleEvent(second, None, None)]
            assert handler._get_stable_module_events(healthy) == [
                module_event.ModuleEvent(healthy, sfp.SFP_STATUS_INSERTED, None)]
            assert handler.next_work_at() == pytest.approx(100.1)
            assert handler.finish_pending_work() == []
            assert first.is_eeprom_readable.call_count == second.is_eeprom_readable.call_count == 1

            first.is_eeprom_readable.return_value = True
            now.return_value = 100.1
            assert handler.finish_pending_work() == [module_event.ModuleEvent(first, sfp.SFP_STATUS_INSERTED, None)]
            now.return_value = 102
            assert handler.finish_pending_work() == []
            assert handler.next_work_at() == 104
            second.is_eeprom_readable.return_value = True
            now.return_value = 104
            assert handler.finish_pending_work() == [module_event.ModuleEvent(second, sfp.SFP_STATUS_INSERTED, None)]
            assert handler.next_work_at() is None

    def test_pending_reset_is_visible_before_polling(self, monkeypatch):
        from sonic_platform.wait_sfp_ready_task import WaitSfpReadyTask

        task = WaitSfpReadyTask()
        task._ready_set.add(3)
        monkeypatch.setattr(ModuleDetectionFlow, 'get_wait_ready_task', lambda: task)
        handler, _ = self._handler()
        assert handler.has_pending_work()
        assert handler.has_pending_work()
        assert task.get_ready_set() == {3}
        assert not handler.has_pending_work()


class TestAsicEventMonitor:
    def test_incomplete_sample_does_not_report_an_asic_restart(self, tmp_path):
        ready = tmp_path / 'asic1_ready'
        monitor = module_event.AsicEventMonitor(1, ready_dir=str(tmp_path))
        try:
            ready.write_text('')
            assert monitor.read_transitions() == []
            assert not monitor.is_ready(0)

            ready.write_text('1')
            assert monitor.read_transitions() == [(0, True)]
            for value in ('', 'invalid', '1'):
                ready.write_text(value)
                assert monitor.read_transitions() == []
                assert monitor.is_ready(0)

            ready.write_text('0')
            assert monitor.read_transitions() == [(0, False)]
            ready.write_text('1')
            assert monitor.read_transitions() == [(0, True)]
            ready.unlink()
            assert monitor.read_transitions() == [(0, False)]
        finally:
            monitor.close()

    def test_reports_changes_after_the_first_read(self, tmp_path):
        ready = tmp_path / 'asic1_ready'
        ready.write_text('1')
        monitor = module_event.AsicEventMonitor(1, ready_dir=str(tmp_path))
        assert monitor.fileno() is not None
        assert monitor.read_transitions() == []
        ready.write_text('0')
        assert monitor.is_ready(0)
        assert monitor.read_transitions() == [(0, False)]
        assert not monitor.is_ready(0)
        assert monitor.read_transitions() == []
        ready.unlink()
        assert monitor.read_transitions() == []    # a missing file is not ready
        ready.write_text('1')
        assert monitor.read_transitions() == [(0, True)]

    def test_works_without_a_watch(self, tmp_path):
        monitor = module_event.AsicEventMonitor(1, ready_dir=str(tmp_path / 'missing'))
        assert monitor.fileno() is None
        assert monitor.read_transitions() == [(0, False)]
        assert monitor.read_transitions() == []
        assert not monitor.is_ready(0)


class TestNodeRegistry:
    @staticmethod
    def _port(fds):
        port = mock.MagicMock()
        port.get_asic_index.return_value = 0
        port.get_fd.side_effect = lambda node: fds.get(node)
        return port

    @staticmethod
    def _fd(fileno):
        fd = mock.MagicMock()
        fd.fileno.return_value = fileno
        return fd

    @staticmethod
    def _handler(nodes):
        handler = mock.MagicMock()
        handler.nodes_to_watch.side_effect = lambda port: nodes
        return handler

    @mock.patch('select.poll')
    def test_registration_rollback_and_descriptor_reuse(self, mock_select):
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True)])
        first = self._port({'present': self._fd(1)})
        second = self._port({'present': self._fd(2)})
        handler.on_registered.side_effect = [False, True, True, True]
        assert not registry.refresh(first, handler)
        assert first not in registry._nodes_by_port
        assert registry.refresh(second, handler)
        first.get_fd.side_effect = lambda node: self._fd(1)
        assert registry.refresh(first, handler)
        registry.unregister([first])
        assert registry._nodes_by_port == {second: {'present': 2}}
        assert registry.lookup(1) is None
        assert registry.refresh(first, handler)
        assert registry.lookup(1)[0] is first
        registry.close()
        assert not registry._nodes_by_port

    @mock.patch('select.poll')
    def test_repeated_stale_interrupt_backs_off_without_closing_presence(self, mock_create_poll, monkeypatch):
        now = mock.Mock(return_value=10)
        monkeypatch.setattr(module_event.time, 'monotonic', now)
        present, intr = self._fd(1), self._fd(3)
        port = self._port({'present': present, SFP_SYSFS_INTERRUPT: intr})
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True), (SFP_SYSFS_INTERRUPT, False)])
        intr.seek.side_effect = OSError(errno.ENODEV, 'gone')
        for _ in range(2):
            assert registry.refresh(port, handler)
            with pytest.raises(OSError):
                registry.read(3)
            registry.retire_interrupt(3)
        assert not registry.refresh(port, handler)
        assert registry.lookup(3) is None
        assert registry.lookup(1)[1] is present
        present.close.assert_not_called()
        now.return_value += 1
        assert registry.refresh(port, handler)
        intr.seek.side_effect = None
        intr.read.return_value = '1'
        assert registry.read(3).value == 1
        assert not registry._stale

    @mock.patch('select.poll')
    def test_refresh_keeps_the_nodes_still_watched(self, mock_create_poll):
        present, intr = self._fd(1), self._fd(3)
        port = self._port({'present': present, SFP_SYSFS_INTERRUPT: intr})
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True), (SFP_SYSFS_INTERRUPT, False)])
        assert registry.refresh(port, handler)
        handler.on_registered.assert_called_once_with(port)

        handler.on_registered.reset_mock()
        assert registry.refresh(port, handler)
        handler.on_registered.assert_not_called()
        intr.close.assert_not_called()
        assert registry.lookup(3) == (port, intr, SFP_SYSFS_INTERRUPT)

    @mock.patch('select.poll')
    def test_refresh_closes_a_node_no_longer_watched(self, mock_create_poll):
        hw, power, present = self._fd(1), self._fd(2), self._fd(3)
        port = self._port({'hw_present': hw, 'power_good': power, 'present': present})
        registry = module_event.ModuleNodeRegistry()
        registry.refresh(port, self._handler([('hw_present', True), ('power_good', True)]))
        registry.refresh(port, self._handler([('present', True)]))
        hw.close.assert_called_once_with()
        power.close.assert_called_once_with()
        assert registry.lookup(1) is None and registry.lookup(3) is not None

    @mock.patch('select.poll')
    @mock.patch('sonic_platform.module_event.time.monotonic')
    def test_late_interrupt_is_retried_without_reregistering_presence(self, mock_time, mock_create_poll):
        files = {'present': self._fd(1)}
        port = self._port(files)
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True), (SFP_SYSFS_INTERRUPT, False)])
        mock_time.return_value = 100
        registry.schedule_registration([port])
        registry.reconcile(lambda _: True, handler)
        assert registry.has_node('present')
        assert not registry.has_node(SFP_SYSFS_INTERRUPT)

        files[SFP_SYSFS_INTERRUPT] = self._fd(3)
        mock_time.return_value = 100.5
        registry.reconcile(lambda _: True, handler)
        assert not registry.has_node(SFP_SYSFS_INTERRUPT)
        mock_time.return_value = 101
        registry.reconcile(lambda _: True, handler)
        assert registry.lookup(3) == (port, files[SFP_SYSFS_INTERRUPT], SFP_SYSFS_INTERRUPT)
        assert port.get_fd.call_args_list.count(mock.call('present')) == 1

    @mock.patch('select.poll')
    @mock.patch('sonic_platform.module_event.time.monotonic')
    def test_a_registration_error_retries_only_the_affected_port(self, mock_time, mock_create_poll):
        failed_fd, healthy_fd, retry_fd = self._fd(1), self._fd(2), self._fd(3)
        fds = {'present': failed_fd}
        recovering = self._port(fds)
        healthy = self._port({'present': healthy_fd})
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True)])

        def register(fd, mask):
            if fd is failed_fd:
                raise OSError(errno.ENOENT, 'node went away')

        mock_create_poll.return_value.register.side_effect = register
        mock_time.return_value = 100
        registry.schedule_registration([recovering, healthy])
        registry.reconcile(lambda asic: True, handler)
        failed_fd.close.assert_called_once_with()
        assert registry.lookup(1) is None
        assert registry.lookup(2) == (healthy, healthy_fd, 'present')

        fds['present'] = retry_fd
        registry.reconcile(lambda asic: True, handler)
        assert registry.lookup(3) is None
        mock_time.return_value = 101
        registry.reconcile(lambda asic: True, handler)
        assert registry.lookup(3) == (recovering, retry_fd, 'present')
        healthy.get_fd.assert_called_once_with('present')

    @mock.patch('select.poll')
    @mock.patch('sonic_platform.module_event.time.monotonic')
    def test_a_missing_required_node_is_retried_with_a_backoff(self, mock_time, mock_create_poll):
        fds = {}
        port = self._port(fds)
        port.asic_id = 'asic0'
        registry = module_event.ModuleNodeRegistry()
        handler = self._handler([('present', True)])
        registry.schedule_registration([port])

        mock_time.return_value = 100
        registry.reconcile(lambda asic: True, handler)
        assert port.get_fd.call_count == 1
        registry.reconcile(lambda asic: True, handler)
        assert port.get_fd.call_count == 1      # within the backoff
        fds['present'] = self._fd(1)
        mock_time.return_value = 101
        registry.reconcile(lambda asic: True, handler)
        assert registry.lookup(1) is not None
        registry.reconcile(lambda asic: True, handler)
        assert port.get_fd.call_count == 2      # registered, not pending any more

    @mock.patch('select.poll')
    def test_a_port_of_an_asic_not_ready_waits(self, mock_create_poll):
        port = self._port({'present': self._fd(1)})
        port.get_asic_index.return_value = 1
        registry = module_event.ModuleNodeRegistry()
        registry.schedule_registration([port])
        registry.reconcile(lambda port: port.get_asic_index() != 1, self._handler([('present', True)]))
        port.get_fd.assert_not_called()


class TestObserver:
    def test_replacement_and_unrelated_changes_are_batched(self):
        observer = module_event.ModuleEventObserver('elsfp')
        banks = (1, 2, 3, 4)
        present = module_event.PortEvent(banks, '1', None)
        removed = module_event.PortEvent(banks, '0', None)
        observer.publish([present])
        assert observer.read_events()['elsfp'] == dict.fromkeys(banks, '1')
        for _ in range(10001):
            observer.publish([removed, present])
        observer.publish([module_event.PortEvent((5,), '2', 'fault')])
        assert len(observer._modules) == len(observer._dirty) == 2
        assert observer.read_events() == {'elsfp': {1: '0', 2: '0', 3: '0', 4: '0', 5: '2'},
                                          'elsfp_error': {5: 'fault'}}
        assert observer.read_events() == {'elsfp': dict.fromkeys(banks, '1'), 'elsfp_error': {}}
        assert observer.read_events() is None

    def test_removal_between_reads_cancels_replacement(self):
        observer = module_event.ModuleEventObserver('sfp')
        removed = module_event.PortEvent((1,), '0', None)
        inserted = module_event.PortEvent((1,), '1', None)
        observer.publish([removed, inserted])
        assert observer.read_events()['sfp'] == {1: '0'}
        observer.publish([removed])
        assert observer.read_events() is None
        observer.publish([inserted, removed])
        assert observer.read_events() is None

    def test_latest_status_and_error_are_atomic(self):
        observer = module_event.ModuleEventObserver('sfp')
        old = module_event.PortEvent((2,), '2', 'old')
        new = module_event.PortEvent((2,), '2', 'new')
        present = module_event.PortEvent((2,), '1', None)
        observer.publish([old, new])
        assert observer.read_events() == {'sfp': {2: '2'}, 'sfp_error': {2: 'new'}}
        observer.publish([new])
        assert observer.read_events() is None
        observer.publish([old])
        assert observer.read_events()['sfp_error'] == {2: 'old'}
        observer.publish([new, present])
        assert observer.read_events() == {'sfp': {2: '1'}, 'sfp_error': {}}
        observer.publish([old, present])
        assert observer.read_events() is None

    def test_wake_preserves_pending_module_and_interrupts_empty_wait(self):
        observer = module_event.ModuleEventObserver('sfp')
        observer.publish([module_event.PortEvent((1,), '0', None)])
        observer.wake()
        assert observer.read_events()['sfp'] == {1: '0'}
        observer.wake()
        with mock.patch.object(observer._condition, 'wait', side_effect=AssertionError('unexpected wait')):
            assert observer.read_events(5) is None

    def test_wait_for_an_event_from_another_thread(self):
        observer = module_event.ModuleEventObserver('elsfp')
        timer = threading.Timer(0.2, observer.publish, args=([module_event.PortEvent((1,), '1', None)],))
        timer.start()
        try:
            assert observer.read_events(5) == {'elsfp': {1: '1'}, 'elsfp_error': {}}
        finally:
            timer.cancel()


class TestPollerLifecycle:
    @pytest.fixture
    def worker(self, monkeypatch):
        shutdown = threading.Event()
        monkeypatch.setattr(module_event.utils, '_shutdown_event', shutdown)
        c = chassis.Chassis.__new__(chassis.Chassis)
        c.sfp_event = None
        c._module_event_observers = {key: module_event.ModuleEventObserver(key)
                                     for key in (module_event.SFP_KEY, module_event.CPO_KEY)}
        c._module_event_start_lock = threading.Lock()
        c._host_startup_done = False
        c._module_event_poller = None
        c._module_event_poller_retry_at = 0
        poller = module_event.ModuleEventPoller(
            c, mock.Mock(), c._module_event_observers, mock.Mock(), registry=mock.Mock(), forwarder=mock.Mock())
        poller._registry.next_read_at.return_value = None
        poller._asic_monitor.read_transitions.return_value = []
        monkeypatch.setattr(module_event.ModuleEventPoller, 'create', mock.Mock(return_value=poller))
        yield c, poller, shutdown
        shutdown.set()
        if poller.ident is not None:
            poller.join(timeout=2)
            assert not poller.is_alive()

    @pytest.mark.parametrize('method, key', [
        ('get_change_event', module_event.SFP_KEY),
        ('get_elsfp_change_event', module_event.CPO_KEY),
    ])
    def test_either_observer_starts_the_worker(self, worker, method, key):
        c, poller, shutdown = worker
        events = {key: {5: '1'}, f'{key}_error': {}}

        def cycle(timeout):
            assert threading.current_thread() is poller
            assert timeout == module_event.MAX_POLL_WAIT_MS
            c._module_event_observers[key].publish([module_event.PortEvent((5,), '1', None)])
            shutdown.wait(2)

        poller.run_once = mock.Mock(side_effect=cycle)
        assert getattr(c, method)(timeout=1000) == (True, events)
        assert c._module_event_poller is poller and poller.daemon
        module_event.ModuleEventPoller.create.assert_called_once_with(c, c._module_event_observers)

    def test_simultaneous_calls_share_one_worker_and_keep_their_own_events(self, worker):
        c, poller, shutdown = worker
        sfp_events = {'sfp': {5: '0'}, 'sfp_error': {}}
        cpo_events = {'elsfp': {1: '1'}, 'elsfp_error': {}}
        ready = threading.Barrier(2)

        def cycle(timeout):
            c._module_event_observers[module_event.SFP_KEY].publish([module_event.PortEvent((5,), '0', None)])
            c._module_event_observers[module_event.CPO_KEY].publish([module_event.PortEvent((1,), '1', None)])
            shutdown.wait(2)

        def read(api):
            ready.wait(timeout=2)
            return api(timeout=1000)

        poller.run_once = mock.Mock(side_effect=cycle)
        with ThreadPoolExecutor(max_workers=2) as tasks:
            sfp_result = tasks.submit(read, c.get_change_event)
            cpo_result = tasks.submit(read, c.get_elsfp_change_event)
            assert sfp_result.result() == (True, sfp_events)
            assert cpo_result.result() == (True, cpo_events)
        module_event.ModuleEventPoller.create.assert_called_once_with(c, c._module_event_observers)

    def test_no_cpo_port_no_cpo_events(self, worker):
        c, poller, shutdown = worker
        del c._module_event_observers[module_event.CPO_KEY]
        assert c.get_elsfp_change_event(timeout=1) == (True, {'elsfp': {}})
        module_event.ModuleEventPoller.create.assert_not_called()

        poller.run_once = mock.Mock(side_effect=lambda timeout: shutdown.wait(2))
        assert c.get_change_event(timeout=10) == (True, {'sfp': {}})
        module_event.ModuleEventPoller.create.assert_called_once_with(c, c._module_event_observers)

    def test_readers_return_on_shutdown_even_if_the_worker_is_still_busy(self, worker, monkeypatch):
        c, poller, shutdown = worker
        monkeypatch.setattr(module_event, 'MAX_POLL_WAIT_MS', 25)
        entered = threading.Event()
        release = threading.Event()
        readers_waiting = []
        for observer in c._module_event_observers.values():
            waiting = threading.Event()
            readers_waiting.append(waiting)

            def read_events(timeout_s=0, read=observer.read_events, ready=waiting):
                if timeout_s > 0:
                    ready.set()
                return read(timeout_s)

            monkeypatch.setattr(observer, 'read_events', read_events)

        def poll(timeout):
            entered.set()
            release.wait(2)
            return []

        poller._handler.prepare_modules.return_value = []
        poller._asic_monitor.read_transitions.return_value = []
        poller._registry.has_node.return_value = False
        poller._registry.poll.side_effect = poll
        c.get_sfp_list_for_polling = mock.Mock(return_value=[])
        with ThreadPoolExecutor(max_workers=2) as tasks:
            try:
                sfp_result = tasks.submit(c.get_change_event, 0)
                cpo_result = tasks.submit(c.get_elsfp_change_event, 0)
                assert entered.wait(1)
                assert all(waiting.wait(1) for waiting in readers_waiting)
                shutdown.set()
                assert sfp_result.result(timeout=1) == (True, {'sfp': {}})
                assert cpo_result.result(timeout=1) == (True, {'elsfp': {}})
                assert poller.is_alive()
            finally:
                shutdown.set()
                release.set()
        poller.join(timeout=1)
        poller._registry.close.assert_called_once_with()
        poller._asic_monitor.close.assert_called_once_with()
        poller._forwarder.stop.assert_called_once_with()

    def test_shutdown_interrupts_driver_readiness_wait(self, worker, monkeypatch):
        c, poller, shutdown = worker
        entered = threading.Event()

        def unavailable(path):
            entered.set()
            return False

        def prepare_modules():
            assert not DeviceDataManager.wait_sysfs_ready(1, timeout=300, interval=30)
            return []

        monkeypatch.setattr(DeviceDataManager, 'check_sysfs_access', unavailable)
        monkeypatch.setattr(DeviceDataManager, 'is_module_host_management_mode', lambda: True)
        poller._handler.prepare_modules.side_effect = prepare_modules
        assert c.get_change_event(timeout=10) == (True, {'sfp': {}})
        assert entered.wait(1)
        shutdown.set()
        poller.join(timeout=1)

        assert not poller.is_alive()
        assert poller.error is None
        poller._registry.poll.assert_not_called()

    def test_shutdown_before_first_call_skips_startup(self, worker):
        c, _, shutdown = worker
        shutdown.set()
        assert c.get_change_event(timeout=0) == (True, {'sfp': {}})
        assert c.get_elsfp_change_event(timeout=0) == (True, {'elsfp': {}})
        module_event.ModuleEventPoller.create.assert_not_called()

    def test_fatal_worker_error_returns_empty_to_both_event_apis(self, worker, monkeypatch):
        c, poller, _ = worker
        monkeypatch.setattr(module_event, 'MAX_POLL_WAIT_MS', 10)
        log_error = mock.Mock()
        monkeypatch.setattr(module_event.logger, 'log_error', log_error)
        failure = OSError(errno.EIO, 'poll failed')
        poller.run_once = mock.Mock(side_effect=failure)
        assert c.get_change_event(timeout=1000) == (True, {'sfp': {}})
        assert c.get_elsfp_change_event(timeout=1000) == (True, {'elsfp': {}})
        assert poller.error is failure
        log_error.assert_called_once_with(f'Module event poller failed: {failure!r}')
        module_event.ModuleEventPoller.create.assert_called_once_with(c, c._module_event_observers)

    def test_replacement_reuses_busy_fault_worker(self, worker, monkeypatch):
        from sonic_platform.fault_indication_task import FaultIndicationTask

        c, failed, shutdown = worker
        entered, release, done = threading.Event(), threading.Event(), threading.Event()
        processed = []

        def process(task, port, arrival):
            processed.append((task, port))
            if len(processed) == 1:
                entered.set()
                release.wait(5)
            else:
                done.set()

        monkeypatch.setattr(FaultIndicationTask, '_setup_db_connections', mock.Mock())
        monkeypatch.setattr(FaultIndicationTask, '_build_first_split_map', mock.Mock())
        monkeypatch.setattr(FaultIndicationTask, '_sweep_if_due', mock.Mock())
        monkeypatch.setattr(FaultIndicationTask, '_process_one', process)
        failed._forwarder = module_event.FaultInterruptForwarder(c)
        first, second = mock.Mock(oe_id=0, els_id=0), mock.Mock(oe_id=1, els_id=1)
        failed._forwarder.forward(module_event.NodeEvent(first, SFP_SYSFS_INTERRUPT, 1, False))
        task = failed._forwarder._task
        replacement = module_event.ModuleEventPoller(c, mock.Mock(), c._module_event_observers,
                                                      mock.Mock(), registry=mock.Mock())
        try:
            assert entered.wait(2)
            failed.run_once = mock.Mock(side_effect=RuntimeError('poll failed'))
            failed.start()
            failed.join(timeout=2)
            assert not failed.is_alive() and failed.error is not None
            replacement.recover_from(failed)
            replacement._forwarder.forward(module_event.NodeEvent(second, SFP_SYSFS_INTERRUPT, 1, False))
            assert replacement._forwarder._task is task
            release.set()
            assert done.wait(2)
            assert processed == [(task, first), (task, second)]
        finally:
            release.set()
            shutdown.set()
            replacement.close()
            task.join(timeout=2)
        assert not task.is_alive()

    def test_replacement_poller_reports_a_plug_missed_after_handler_failure(self, worker, tmp_path):
        c, failed, shutdown = worker
        failed._asic_monitor.read_transitions.return_value = []
        failed._asic_monitor._asic_status = {0: True}
        failed._handler.prepare_modules.side_effect = RuntimeError('handler failed')
        assert c.get_change_event(timeout=1000) == (True, {'sfp': {}})
        failed.join(timeout=1)
        assert not failed.is_alive()
        failed._registry.close.assert_called_once()

        ready = tmp_path / 'asic1_ready'
        ready.write_text('1')
        present = tmp_path / 'present'
        present.write_text('1')
        port = sfp.SFP(0)
        port.get_fd = lambda node: present.open()
        port.get_module_status = lambda: present.read_text()
        port.is_eeprom_readable = lambda: True
        c.initialize_sfp = mock.Mock()
        c.get_sfp_list_for_polling = mock.Mock(return_value=[port])
        c.reinit_sfps = mock.Mock()
        registry = module_event.ModuleNodeRegistry()
        notification = threading.Event()

        def poll(timeout_ms):
            if not notification.wait(timeout_ms / 1000):
                return []
            notification.clear()
            return list(registry._nodes)

        registry._poll.poll = poll
        notification.set()
        replacement = module_event.ModuleEventPoller(
            c, module_event.FirmwareMgmtHandler(c), c._module_event_observers,
            module_event.AsicEventMonitor(1, ready_dir=str(tmp_path)),
            registry=registry, forwarder=mock.Mock())
        module_event.ModuleEventPoller.create.return_value = replacement
        c._module_event_poller_retry_at = 0
        try:
            assert c.get_change_event(timeout=1000) == (True, {'sfp': {1: '1'}, 'sfp_error': {}})
            assert c._module_event_poller is replacement
            present.write_text('0')
            notification.set()
            assert c.get_change_event(timeout=1000) == (True, {'sfp': {1: '0'}, 'sfp_error': {}})
            present.write_text('1')
            notification.set()
            assert c.get_change_event(timeout=1000) == (True, {'sfp': {1: '1'}, 'sfp_error': {}})
            assert module_event.ModuleEventPoller.create.call_count == 2
        finally:
            shutdown.set()
            if replacement.ident is not None:
                replacement.join(timeout=2)
                assert not replacement.is_alive()
            else:
                replacement.close()

    @pytest.mark.parametrize('stage', ['create', 'start'])
    def test_startup_error_logs_and_returns_empty(self, worker, monkeypatch, stage):
        c, poller, _ = worker
        monkeypatch.setattr(module_event, 'MAX_POLL_WAIT_MS', 10)
        failure = RuntimeError('worker unavailable')
        if stage == 'create':
            module_event.ModuleEventPoller.create.side_effect = failure
        else:
            poller.start = mock.Mock(side_effect=failure)
        log_error = mock.Mock()
        monkeypatch.setattr(chassis.logger, 'log_error', log_error)

        assert c.get_change_event(timeout=1000) == (True, {'sfp': {}})
        assert c._module_event_poller is None
        log_error.assert_called_once_with(f'Failed to start module event poller: {failure!r}')
        if stage == 'start':
            poller._registry.close.assert_called_once()
            poller._asic_monitor.close.assert_called_once()

    def test_pre_worker_lookups_leave_late_insertions_for_poller(self, worker, monkeypatch):
        c, _, _ = worker
        monkeypatch.setattr(DeviceDataManager, 'is_module_host_management_mode', lambda: True)
        c.initialize_sfp = mock.Mock()
        port = mock.Mock(state=STATE_SW_CONTROL, sdk_index=1)
        port.get_change_event_status.return_value = sfp.SFP_STATUS_INSERTED
        c.module_host_mgmt_initializer = mock.Mock()
        initialize = c.module_host_mgmt_initializer.initialize
        initialize.side_effect = [[], [port], []]

        c.sfp_wait_ready_and_initialize()
        c.sfp_wait_ready_and_initialize()
        initialize.assert_called_once_with(c)
        handler = module_event.SoftwareMgmtHandler(c, lambda _: True)
        assert handler.prepare_modules() == [module_event.ModuleEvent(port, '1', None)]
        assert handler.prepare_modules() == []

    def test_port_lookup_leaves_runtime_preparation_to_the_worker(self, worker, monkeypatch):
        c, poller, shutdown = worker
        c.module_host_mgmt_initializer = mock.Mock()
        c.initialize_sfp = mock.Mock()
        monkeypatch.setattr(DeviceDataManager, 'is_module_host_management_mode', lambda: True)
        poller.run_once = mock.Mock(side_effect=lambda timeout: shutdown.wait(2))

        c.sfp_wait_ready_and_initialize()
        c.module_host_mgmt_initializer.initialize.assert_called_once_with(c)
        assert c.get_change_event(timeout=10) == (True, {'sfp': {}})
        c.sfp_wait_ready_and_initialize()

        c.module_host_mgmt_initializer.initialize.assert_called_once_with(c)
        c.initialize_sfp.assert_called_once_with()

    def test_poller_is_visible_to_port_lookup_before_worker_starts(self, worker, monkeypatch):
        c, poller, shutdown = worker
        c.module_host_mgmt_initializer = mock.Mock()
        c.initialize_sfp = mock.Mock()
        monkeypatch.setattr(DeviceDataManager, 'is_module_host_management_mode', lambda: True)
        real_start = poller.start

        def start_and_lookup():
            assert c._module_event_poller is poller
            c.sfp_wait_ready_and_initialize()
            real_start()

        poller.start = start_and_lookup
        poller.run_once = mock.Mock(side_effect=lambda timeout: shutdown.wait(2))

        assert c.get_change_event(timeout=10) == (True, {'sfp': {}})
        c.module_host_mgmt_initializer.initialize.assert_not_called()
        c.initialize_sfp.assert_called_once_with()

    def test_worker_failure_during_wait_returns_empty_even_with_queued_event(self, worker, monkeypatch):
        c, poller, _ = worker
        monkeypatch.setattr(module_event, 'MAX_POLL_WAIT_MS', 10)
        poller.start = mock.Mock()
        failure = OSError(errno.EIO, 'poll failed')

        def read_with_mid_wait_failure(timeout=0):
            poller.error = failure
            return {'sfp': {1: '1'}}

        monkeypatch.setattr(c._module_event_observers[module_event.SFP_KEY], 'read_events', read_with_mid_wait_failure)

        assert c.get_change_event(timeout=1000) == (True, {'sfp': {}})
