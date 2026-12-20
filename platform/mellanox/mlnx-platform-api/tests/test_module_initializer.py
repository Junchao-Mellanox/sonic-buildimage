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

import os
import sys

import pytest

if sys.version_info.major == 3:
    from unittest import mock
else:
    import mock

test_path = os.path.dirname(os.path.abspath(__file__))
modules_path = os.path.dirname(test_path)
sys.path.insert(0, modules_path)

from sonic_platform import chassis
from sonic_platform import module_host_mgmt_initializer
from sonic_platform.device_data import DeviceDataManager
from sonic_platform.module_detection_flow import (
    ModuleDetectionFlow, STATE_INIT, STATE_NOT_PRESENT, STATE_POWERED_ON, STATE_RESETTING, STATE_SW_CONTROL,
)


@pytest.mark.parametrize('asic_id', [2, 'asic2'])
def test_asic_ready_file_path(asic_id, tmp_path, monkeypatch):
    monkeypatch.setattr(module_host_mgmt_initializer, 'ASIC_READY_DIR', str(tmp_path))
    path = str(tmp_path / 'module_host_mgmt_asic_ready_asic2')
    assert module_host_mgmt_initializer.get_asic_ready_file_path(asic_id) == path
    assert module_host_mgmt_initializer.get_asic_ready_file_path(asic_id, partial=True) == path + '.partial'


class TestModuleInitializer:

    @mock.patch('sonic_platform.device_data.DeviceDataManager.is_sysfs_ready', mock.MagicMock(return_value=True))
    @mock.patch('sonic_platform.device_data.DeviceDataManager.get_asic_count', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.chassis.Chassis.get_num_ports', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.chassis.extract_RJ45_ports_index', mock.MagicMock(return_value=[]))
    @mock.patch('sonic_platform.chassis.build_cpo_port_map', mock.MagicMock(return_value=None))
    @mock.patch('sonic_platform.chassis.build_cpo_service_port_map', mock.MagicMock(return_value=None))
    @mock.patch('sonic_platform.device_data.DeviceDataManager.get_sfp_count', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.utils.read_int_from_file')
    @mock.patch('sonic_platform.module_host_mgmt_initializer.ModuleHostMgmtInitializer.is_initialization_owner')
    @mock.patch('sonic_platform.utils.is_host')
    def test_initialize(self, mock_is_host, mock_owner, mock_read_int):
        # Mock ModuleDetectionFlow.initialize_sfp_modules to avoid thread issues
        def finish_initialization(ports, wait):
            for port in ports:
                port.state = STATE_SW_CONTROL

        mock_init_modules = mock.MagicMock(side_effect=finish_initialization)
        with mock.patch('sonic_platform.module_detection_flow.ModuleDetectionFlow.initialize_sfp_modules',
                        mock_init_modules):
            c = chassis.Chassis()
            initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()

            mock_is_host.return_value = True
            mock_owner.return_value = False
            # called from host side, just wait (calls chassis.initialize_sfp())
            initializer.initialize(c)

            mock_is_host.return_value = False
            # non-initializer-owner called from container side, just wait (calls chassis.initialize_sfp())
            initializer.initialize(c)

            mock_owner.return_value = True
            mock_read_int.return_value = 1  # asic1_ready file returns 1
            initializer.initialize(c)
            # Verify initialization occurred
            assert initializer.initialized_list[0] == True  # asic 0 should be initialized
            assert module_host_mgmt_initializer.initialization_owner
            assert os.path.exists(module_host_mgmt_initializer.get_asic_ready_file_path(0))
            # Verify ModuleDetectionFlow.initialize_sfp_modules was called
            mock_init_modules.assert_called_once()

    @mock.patch('sonic_platform.device_data.DeviceDataManager.is_sysfs_ready', mock.MagicMock(return_value=True))
    @mock.patch('sonic_platform.device_data.DeviceDataManager.get_asic_count', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.utils.read_int_from_file', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.module_host_mgmt_initializer.ModuleHostMgmtInitializer.is_initialization_owner', mock.MagicMock(return_value=True))
    @mock.patch('sonic_platform.utils.is_host', mock.MagicMock(return_value=False))
    def test_initialize_after_waiting_for_lock(self):
        # Two threads call initialize() at the same time. The second one waits for
        # the lock while the first one initializes the ASIC. Then the second one
        # must not initialize it again.
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        mock_chassis = mock.MagicMock()

        class OtherThreadLock:
            def __enter__(self):
                # The other thread held the lock and initialized ASIC 0
                initializer.initialized_list[0] = True

            def __exit__(self, *args):
                return False

        initializer.lock = OtherThreadLock()
        mock_init_modules = mock.MagicMock()
        with mock.patch('sonic_platform.module_detection_flow.ModuleDetectionFlow.initialize_sfp_modules', mock_init_modules), \
                mock.patch.object(initializer, 'remove_asics_from_ready_file') as mock_remove:
            initializer.initialize(mock_chassis)
            mock_remove.assert_not_called()
            mock_init_modules.assert_not_called()
            mock_chassis.initialize_sfp.assert_not_called()

    @mock.patch('sonic_platform.device_data.DeviceDataManager.is_sysfs_ready')
    @mock.patch('sonic_platform.device_data.DeviceDataManager.get_asic_count', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.utils.read_int_from_file', mock.MagicMock(return_value=0))
    @mock.patch('sonic_platform.module_host_mgmt_initializer.ModuleHostMgmtInitializer.is_initialization_owner', mock.MagicMock(return_value=True))
    @mock.patch('sonic_platform.utils.is_host', mock.MagicMock(return_value=False))
    def test_initialize_waits_for_the_asic_to_come_up(self, mock_sysfs_ready):
        # While the ASIC is down, every call only creates the ports. The
        # initialization starts when the ASIC comes up.
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        mock_chassis = mock.MagicMock()
        with mock.patch('sonic_platform.module_detection_flow.ModuleDetectionFlow.initialize_sfp_modules') as mock_init_modules:
            initializer.initialize(mock_chassis)
            initializer.initialize(mock_chassis)
        mock_sysfs_ready.assert_not_called()
        mock_init_modules.assert_not_called()
        assert mock_chassis.initialize_sfp.call_count == 2
        assert not initializer.initialized_list[0]

    @mock.patch('sonic_platform.device_data.DeviceDataManager.wait_sysfs_ready')
    @mock.patch('sonic_platform.device_data.DeviceDataManager.is_sysfs_ready')
    @mock.patch('sonic_platform.device_data.DeviceDataManager.get_asic_count', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.utils.read_int_from_file', mock.MagicMock(return_value=1))
    @mock.patch('sonic_platform.module_host_mgmt_initializer.ModuleHostMgmtInitializer.is_initialization_owner', mock.MagicMock(return_value=True))
    @mock.patch('sonic_platform.utils.is_host', mock.MagicMock(return_value=False))
    def test_initialize_without_wait(self, mock_is_sysfs_ready, mock_wait_sysfs):
        # The poll loop calls this on every cycle while an ASIC recovers. It
        # does not wait for the module sysfs, and initializes once it is ready.
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        mock_chassis = mock.MagicMock()
        port = mock.MagicMock(sdk_index=0, state=STATE_SW_CONTROL)
        port.get_asic_index.return_value = 0
        mock_chassis.get_sfp_list_for_polling.return_value = [port]
        mock_chassis._asic_modules_dict = {'asic0': {port}}
        mock_is_sysfs_ready.return_value = False
        with mock.patch('sonic_platform.module_detection_flow.ModuleDetectionFlow.initialize_sfp_modules') as mock_init_modules, \
                mock.patch.object(initializer, 'add_asics_to_ready_file'):
            initializer.initialize(mock_chassis, wait=False)
            mock_init_modules.assert_not_called()
            assert not initializer.initialized_list[0]

            mock_is_sysfs_ready.return_value = True
            initializer.initialize(mock_chassis, wait=False)
            mock_init_modules.assert_called_once_with([port], wait=False)
            assert initializer.initialized_list[0]
        mock_wait_sysfs.assert_not_called()

    def test_asic_ready_dir(self, mock_nv_syncd_shared_dirs):
        _, asic_ready_dir = mock_nv_syncd_shared_dirs
        assert asic_ready_dir == '/run/nv-syncd-shared/asic_ready'

    def test_is_initialization_owner(self):
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        assert not initializer.is_initialization_owner()

    @pytest.fixture
    def asics(self, monkeypatch, tmp_path):
        monkeypatch.setattr(DeviceDataManager, 'get_asic_count', lambda: 2)
        monkeypatch.setattr(DeviceDataManager, 'is_module_host_management_mode', lambda: True)
        monkeypatch.setattr(module_host_mgmt_initializer.utils, 'is_host', lambda: False)
        monkeypatch.setattr(module_host_mgmt_initializer, 'ASIC_READY_DIR', str(tmp_path))
        monkeypatch.setattr(module_host_mgmt_initializer, 'PARTIAL_READY_OWNER_UID', os.geteuid())
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        monkeypatch.setattr(initializer, 'is_initialization_owner', lambda: True)
        switch = mock.Mock()
        ports = [mock.Mock(sdk_index=2, state=STATE_SW_CONTROL),
                 mock.Mock(sdk_index=7, state=STATE_SW_CONTROL)]
        for asic, port in enumerate(ports):
            port.get_asic_index.return_value = asic
        switch.get_sfp_list_for_polling.return_value = ports
        return initializer, switch, ports

    @pytest.mark.parametrize('wait', [True, False])
    def test_ready_asic_checks_only_its_own_sdk_modules(self, asics, wait, monkeypatch):
        initializer, switch, ports = asics
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: asic == 1)
        accessible = mock.Mock(side_effect=lambda path: '/module7/' in path)
        monkeypatch.setattr(DeviceDataManager, 'check_sysfs_access', accessible)
        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            initializer.initialize(switch, wait=wait)
        start.assert_called_once_with([ports[1]], wait=wait)
        assert initializer.initialized_list == [False, True]
        assert accessible.called
        assert all('/module7/' in call.args[0] for call in accessible.call_args_list)

    @pytest.mark.parametrize('final_state', [STATE_SW_CONTROL, STATE_NOT_PRESENT])
    @pytest.mark.parametrize('pending_state', [STATE_INIT, STATE_RESETTING, STATE_POWERED_ON])
    def test_pending_detection_allows_watches_but_delays_marker(self, asics, pending_state, final_state, monkeypatch):
        initializer, switch, ports = asics
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: True)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: True)
        first, _ = ports
        first.state = pending_state
        marker = module_host_mgmt_initializer.get_asic_ready_file_path(0)
        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            initializer.initialize(switch, wait=False)
            assert initializer.initialized_list == [False, True]
            assert initializer.can_register(first)
            assert not os.path.exists(marker)

            initializer.initialize(switch, wait=False)
            assert not os.path.exists(marker)
            first.state = final_state
            initializer.initialize(switch, wait=False)
        start.assert_called_once_with(ports, wait=False)
        assert initializer.initialized_list == [True, True]
        assert os.path.exists(marker)

    def test_ready_asic_starts_while_another_has_missing_nodes(self, asics, monkeypatch):
        initializer, switch, ports = asics
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: True)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: indices == [7])
        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            initializer.initialize(switch, wait=False)
        start.assert_called_once_with([ports[1]], wait=False)
        assert initializer.initialized_list == [False, True]
        assert not initializer.can_register(ports[0])

    def test_missing_module_does_not_block_a_peer_on_the_same_asic(self, asics, monkeypatch):
        initializer, switch, ports = asics
        late, other_asic = ports
        peer = mock.Mock(sdk_index=3, state=STATE_SW_CONTROL)
        peer.get_asic_index.return_value = 0
        switch.get_sfp_list_for_polling.return_value = [late, peer, other_asic]
        ready_modules = {3, 7}
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: True)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: all(i in ready_modules for i in indices))
        is_initialized = module_host_mgmt_initializer.is_module_initialized
        marker = module_host_mgmt_initializer.get_asic_ready_file_path(0)

        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            assert initializer.initialize(switch, wait=False) == [peer, other_asic]
            start.assert_called_once_with([peer, other_asic], wait=False)
            assert not os.path.exists(marker)
            assert not is_initialized(0, 2)
            assert is_initialized(0, 3)
            assert initializer.can_register(peer)
            assert not initializer.can_register(late)
            shutdown = module_host_mgmt_initializer.utils.get_shutdown_event()
            with mock.patch.object(shutdown, 'wait', side_effect=AssertionError('startup waited for a late peer')):
                assert initializer.initialize(switch, wait=True) == []

            ready_modules.add(2)
            late.state = STATE_RESETTING
            assert initializer.initialize(switch, wait=False) == []
            start.assert_called_with([late], wait=False)
            assert initializer.can_register(late)
            assert not is_initialized(0, 2)
            assert is_initialized(0, 3)

            late.state = STATE_SW_CONTROL
            assert initializer.initialize(switch, wait=False) == [late]
            assert initializer.initialized_list == [True, True]
            assert is_initialized(0, 2)
            assert is_initialized(0, 3)
            assert not os.path.exists(f'{marker}.partial')
            assert initializer.initialize(switch, wait=False) == []

            # Rebuild a partial marker on another recovery and then take the
            # ASIC down. The previous generation must stop authorizing presence.
            initializer.request_initialization(0)
            ready_modules.remove(2)
            assert initializer.initialize(switch, wait=False) == [peer]
            assert is_initialized(0, 3)
            initializer.request_initialization(0)
            assert not is_initialized(0, 3)

    @pytest.mark.parametrize('partial', [False, True])
    def test_non_owner_cannot_clear_recovered_markers(self, asics, monkeypatch, partial):
        owner, switch, ports = asics
        peer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        monkeypatch.setattr(peer, 'is_initialization_owner', lambda: False)
        if partial:
            owner._write_partial_ready_file(0, [ports[0]])
        else:
            owner.add_asics_to_ready_file([0])
            owner.initialized_list = [True, True]
        assert module_host_mgmt_initializer.is_module_initialized(0, 2)

        # A second poller sees the ASIC transition after xcvrd has published.
        peer.request_initialization(0)
        assert peer.initialize(switch, wait=False) == []
        assert module_host_mgmt_initializer.is_module_initialized(0, 2)
        assert module_host_mgmt_initializer.is_module_initialized(0, 3) == (not partial)
        owner.request_initialization(0)
        assert not module_host_mgmt_initializer.is_module_initialized(0, 2)

    def test_port_recovery_preserves_healthy_sibling_and_other_asic(self, asics, monkeypatch):
        initializer, switch, ports = asics
        sibling = mock.Mock(sdk_index=3, state=STATE_SW_CONTROL)
        sibling.get_asic_index.return_value = 0
        ports.append(sibling)
        available = {2, 3, 7}
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: True)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: indices[0] in available)
        visible = module_host_mgmt_initializer.is_module_initialized
        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            initializer.initialize(switch, wait=False)
            start.reset_mock()
            available.remove(2)
            for _ in range(2):
                initializer.request_port_initialization(switch, {ports[0]})
                assert initializer.initialize(switch, wait=False) == []
                assert not initializer.can_register(ports[0])
                assert initializer.can_register(sibling)
                assert not visible(0, 2)
                assert visible(0, 3) and visible(1, 7)
            start.assert_not_called()
            available.add(2)
            assert initializer.initialize(switch, wait=False) == [ports[0]]
            start.assert_called_once_with([ports[0]], wait=False)
            assert initializer.initialized_list == [True, True]
            assert visible(0, 2) and visible(0, 3) and visible(1, 7)

    def test_partial_startup_returns_without_leaving_an_empty_reset_entry(self, asics, monkeypatch):
        _, switch, ports = asics
        late, peer = ports
        peer.get_asic_index.return_value = 0
        monkeypatch.setattr(DeviceDataManager, 'get_asic_count', lambda: 1)
        initializer = module_host_mgmt_initializer.ModuleHostMgmtInitializer()
        monkeypatch.setattr(initializer, 'is_initialization_owner', lambda: True)
        monkeypatch.setattr(initializer, '_is_asic_ready', lambda asic: True)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: indices == [peer.sdk_index])
        shutdown = module_host_mgmt_initializer.utils.get_shutdown_event()

        with mock.patch.object(shutdown, 'wait', side_effect=AssertionError('startup waited for a late peer')), \
                mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            assert initializer.initialize(switch, wait=True) == [peer]
            assert not initializer._initializing_ports
            assert not initializer.initialized_list[0]
            assert initializer.is_port_initialized(peer)
            assert not initializer.can_register(late)
            assert initializer.initialize(switch, wait=True) == []
        start.assert_called_once_with([peer], wait=True)

    def test_partial_marker_recreates_the_ready_directory(self, tmp_path, monkeypatch):
        marker_directory = tmp_path / 'asic_ready'
        monkeypatch.setattr(module_host_mgmt_initializer, 'ASIC_READY_DIR', str(marker_directory))
        monkeypatch.setattr(module_host_mgmt_initializer, 'PARTIAL_READY_OWNER_UID', os.geteuid())
        port = mock.Mock(sdk_index=7)

        module_host_mgmt_initializer.ModuleHostMgmtInitializer._write_partial_ready_file(0, [port])

        assert module_host_mgmt_initializer.is_module_initialized(0, port.sdk_index)

    def test_poller_initialization_uses_the_sampled_asic_state(self, asics, monkeypatch):
        initializer, switch, ports = asics
        raw_read = mock.Mock(return_value=True)
        monkeypatch.setattr(initializer, '_is_asic_ready', raw_read)
        monkeypatch.setattr(DeviceDataManager, 'is_sysfs_ready', lambda indices: True)
        with mock.patch.object(ModuleDetectionFlow, 'initialize_sfp_modules') as start:
            initializer.initialize(switch, wait=False, is_asic_ready=lambda asic: asic == 0)
        raw_read.assert_not_called()
        start.assert_called_once_with([ports[0]], wait=False)
        assert initializer.initialized_list == [True, False]


class TestPartialReadyMarker:
    @pytest.fixture
    def marker(self, tmp_path, monkeypatch):
        monkeypatch.setattr(module_host_mgmt_initializer, 'ASIC_READY_DIR', str(tmp_path))
        monkeypatch.setattr(module_host_mgmt_initializer, 'PARTIAL_READY_OWNER_UID', os.geteuid())
        return tmp_path / f'{module_host_mgmt_initializer.ASIC_READY_FILE_PREFIX}_asic0.partial'

    @pytest.fixture
    def regular_marker(self, marker):
        marker.write_text('3 7')
        marker.chmod(0o644)
        return marker

    def test_accepts_a_regular_marker_from_the_writer(self, regular_marker):
        assert module_host_mgmt_initializer.is_module_initialized(0, 7)
        assert not module_host_mgmt_initializer.is_module_initialized(0, 4)

    def test_rejects_a_marker_owned_by_another_user(self, regular_marker, monkeypatch):
        monkeypatch.setattr(module_host_mgmt_initializer, 'PARTIAL_READY_OWNER_UID', os.geteuid() + 1)
        assert not module_host_mgmt_initializer.is_module_initialized(0, 7)

    def test_rejects_a_marker_other_users_can_write(self, regular_marker):
        regular_marker.chmod(0o664)
        assert not module_host_mgmt_initializer.is_module_initialized(0, 7)

    def test_rejects_a_symlink(self, regular_marker):
        target = regular_marker.rename(regular_marker.with_suffix('.target'))
        regular_marker.symlink_to(target)
        assert not module_host_mgmt_initializer.is_module_initialized(0, 7)

    def test_rejects_a_directory(self, marker):
        marker.mkdir()
        assert not module_host_mgmt_initializer.is_module_initialized(0, 7)

    def test_rejects_an_oversized_marker(self, regular_marker, monkeypatch):
        monkeypatch.setattr(module_host_mgmt_initializer, 'MAX_PARTIAL_READY_BYTES', 3)
        regular_marker.write_text('3 7 9')
        assert not module_host_mgmt_initializer.is_module_initialized(0, 7)

    def test_rejects_a_marker_that_grows_after_the_size_check(self, regular_marker, monkeypatch):
        monkeypatch.setattr(module_host_mgmt_initializer, 'MAX_PARTIAL_READY_BYTES', 3)
        info = regular_marker.stat()
        smaller = mock.Mock(st_mode=info.st_mode, st_uid=info.st_uid, st_size=info.st_size)
        regular_marker.write_text('3 7 9')
        with mock.patch.object(module_host_mgmt_initializer.os, 'fstat', return_value=smaller):
            assert not module_host_mgmt_initializer.is_module_initialized(0, 7)
