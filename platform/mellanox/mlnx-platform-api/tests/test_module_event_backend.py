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

import errno
import os
import re
import select
from contextlib import ExitStack
from unittest.mock import Mock, mock_open

import pytest

from sonic_platform import module_event, module_event_backend, nvidia_sysfs_eeprom as driver
from sonic_platform.nvidia_sysfs_eeprom import bank_pages_root, module_attr_path, module_pages_root
from sonic_platform.sfp import SFP


@pytest.fixture(autouse=True)
def clean_modsim_config(monkeypatch, tmp_path):
    monkeypatch.delenv(module_event_backend.MODSIM_ENV, raising=False)
    monkeypatch.setattr(module_event_backend, 'MODSIM_HOST_EEPROM', str(tmp_path / 'host-eeprom'))
    monkeypatch.setattr(module_event_backend.utils, 'is_host', lambda: False)
    module_event_backend._uses_hardware_paths.cache_clear()
    module_event_backend._modsim_root.cache_clear()
    module_event_backend._local_module_selection.cache_clear()
    module_event_backend._log_host_routing.cache_clear()
    yield
    module_event_backend._uses_hardware_paths.cache_clear()
    module_event_backend._modsim_root.cache_clear()
    module_event_backend._local_module_selection.cache_clear()
    module_event_backend._log_host_routing.cache_clear()


@pytest.fixture
def modsim_root(tmp_path, monkeypatch):
    root = tmp_path / 'sonic-modsim'
    root.mkdir(mode=0o700)
    monkeypatch.setattr(module_event_backend, 'MODSIM_ROOT', str(root))
    monkeypatch.setattr(module_event_backend, 'MODSIM_OWNER_UID', os.getuid())
    monkeypatch.setenv(module_event_backend.MODSIM_ENV, '1')
    return root


@pytest.fixture
def host_session(modsim_root, monkeypatch):
    monkeypatch.delenv(module_event_backend.MODSIM_ENV)
    monkeypatch.setattr(module_event_backend.utils, 'is_host', lambda: True)
    monkeypatch.setattr(module_event_backend, 'MODSIM_HOST_TARGET', re.compile(re.escape(str(modsim_root))))
    (modsim_root / 'session').write_text('modsim')
    (modsim_root / 'eeprom-modules').write_text('3')
    link = modsim_root.parent / 'host-eeprom'
    link.symlink_to(modsim_root)
    return link


def test_dangling_host_route_blocks_eeprom_read_and_write(host_session, modsim_root, monkeypatch):
    port = SFP(3)
    modsim_root.rename(modsim_root.parent / 'stopped')
    assert host_session.is_symlink()
    write = Mock(return_value=(True, None))
    monkeypatch.setattr(port, '_write_eeprom', write)
    read = Mock(side_effect=AssertionError('unexpected hardware EEPROM access'))
    monkeypatch.setattr(driver, 'open', read, raising=False)
    assert port.read_eeprom(0, 1) is None
    read.assert_not_called()
    assert not port.write_eeprom(0, 1, bytearray([1]))
    write.assert_not_called()
    with pytest.raises(ValueError):
        module_pages_root(3)
    host_session.unlink()
    assert module_pages_root(3) == module_event_backend.HW_MODULES + '/module3/eeprom/pages'


@pytest.mark.parametrize('retry', [False, True], ids=['next-page', 'retry'])
def test_eeprom_write_keeps_host_route_until_complete(host_session, modsim_root, monkeypatch, retry):
    port = SFP(3)
    pages = modsim_root / 'modules/module3/eeprom/pages'
    pages.mkdir(parents=True)
    monkeypatch.setattr(port, '_uses_a2h_alias', lambda root: False)
    monkeypatch.setattr(port, '_is_write_protected', lambda *args: False)
    monkeypatch.setattr(driver.time, 'sleep', Mock())
    opened = []

    def open_page(path, **kwargs):
        opened.append(path)
        if len(opened) == 1:
            host_session.unlink()
            if retry:
                raise OSError(errno.EIO, 'retry')
        handle = mock_open()()
        handle.write.return_value = 1
        handle.seek.return_value = 256
        return handle

    monkeypatch.setattr(driver, 'open', open_page, raising=False)
    assert port.write_eeprom(255, 2, bytearray([1, 2]))
    page0 = str(pages / '0/i2c-0x50/data')
    assert opened == [page0] * (2 if retry else 1) + [str(pages / '1/data')]
    assert module_pages_root(3) == module_event_backend.HW_MODULES + '/module3/eeprom/pages'


def test_session_disappearing_during_retry_cannot_redirect_write(host_session, modsim_root, monkeypatch):
    port = SFP(3)
    pages = modsim_root / 'modules/module3/eeprom/pages'
    pages.mkdir(parents=True)
    monkeypatch.setattr(port, '_is_write_protected', lambda *args: False)
    opened = Mock(side_effect=OSError(errno.EIO, 'retry'))
    monkeypatch.setattr(driver, 'open', opened, raising=False)

    def stop_session(_delay):
        host_session.unlink()
        modsim_root.rename(modsim_root.parent / 'stopped')

    monkeypatch.setattr(driver.time, 'sleep', stop_session)
    assert not port.write_eeprom(0, 1, bytearray([1]))
    opened.assert_called_once_with(str(pages / '0/i2c-0x50/data'), mode='r+b', buffering=0)
    assert module_pages_root(3) == module_event_backend.HW_MODULES + '/module3/eeprom/pages'


def test_pmon_without_opt_in_skips_modsim_routing(monkeypatch):
    is_host = Mock(return_value=False)
    host_route = Mock(side_effect=AssertionError('unexpected host Modsim lookup'))
    monkeypatch.setattr(module_event_backend.utils, 'is_host', is_host)
    monkeypatch.setattr(module_event_backend, '_host_modsim_root', host_route)

    module = module_event_backend.HW_MODULES + '/module3'
    ready = module_event_backend.HW_CONFIG + '/asic1_ready'
    for _ in range(2):
        assert module_attr_path(3, 'present') == module + '/present'
        assert module_pages_root(3) == module + '/eeprom/pages'
        assert bank_pages_root(3, 2) == module + '/bank2/eeprom/pages'
        assert module_event_backend.path(ready) == ready

    is_host.assert_called_once_with()
    host_route.assert_not_called()


def test_modsim_redirects_module_and_asic_nodes(modsim_root, monkeypatch):
    hw_config = module_event_backend.HW_CONFIG
    hw_module = module_event_backend.HW_MODULES + '/module3'
    assert module_event_backend.path(hw_config) == str(modsim_root / 'config')
    assert module_event_backend.path(hw_config + '/asic2_ready') == str(modsim_root / 'config/asic2_ready')
    assert module_attr_path(3, 'hw_present') == str(modsim_root / 'modules/module3/hw_present')
    assert module_attr_path(3, 'statuserror') == str(modsim_root / 'modules/module3/statuserror')
    assert module_event_backend.path(hw_config + '/asic_num') == hw_config + '/asic_num'
    assert module_attr_path(3, 'eeprom') == hw_module + '/eeprom'
    assert module_event_backend.path(hw_module + '/bank0/eeprom/pages/0/data') == hw_module + '/bank0/eeprom/pages/0/data'
    assert module_attr_path(3, 'temperature') == hw_module + '/temperature'
    monkeypatch.delenv(module_event_backend.MODSIM_ENV)
    assert module_attr_path(3, 'hw_present') == str(modsim_root / 'modules/module3/hw_present')


def test_event_only_pmon_session_keeps_hardware_eeprom(modsim_root):
    assert module_attr_path(3, 'present') == str(modsim_root / 'modules/module3/present')
    assert module_pages_root(3) == module_event_backend.HW_MODULES + '/module3/eeprom/pages'


def test_pmon_eeprom_session_routes_only_selected_slots(modsim_root):
    (modsim_root / 'eeprom-modules').write_text('3,7')
    hardware = module_event_backend.HW_MODULES
    assert bank_pages_root(3, 2) == str(modsim_root / 'modules/module3/bank2/eeprom/pages')
    assert module_pages_root(7) == str(modsim_root / 'modules/module7/eeprom/pages')
    assert module_attr_path(3, 'hw_present') == str(modsim_root / 'modules/module3/hw_present')
    assert bank_pages_root(4, 2) == hardware + '/module4/bank2/eeprom/pages'
    assert module_attr_path(4, 'hw_present') == hardware + '/module4/hw_present'
    assert module_event_backend.path(module_event_backend.HW_CONFIG) == module_event_backend.HW_CONFIG


def test_host_and_pmon_share_slot_routing_and_host_observes_stop(modsim_root, monkeypatch):
    (modsim_root / 'eeprom-modules').write_text('3')
    (modsim_root / 'session').write_text('modsim\n')
    host_link = modsim_root.parent / 'host-eeprom'
    monkeypatch.setattr(module_event_backend, 'MODSIM_HOST_TARGET', re.compile(re.escape(str(modsim_root))))
    notice = Mock()
    monkeypatch.setattr(module_event_backend.logger, 'log_notice', notice)
    pmon_paths = (bank_pages_root(3, 0), module_attr_path(3, 'hw_present'))

    monkeypatch.delenv(module_event_backend.MODSIM_ENV)
    monkeypatch.setattr(module_event_backend.utils, 'is_host', lambda: True)
    module_event_backend._uses_hardware_paths.cache_clear()
    module_event_backend._modsim_root.cache_clear()
    native = module_event_backend.HW_MODULES + '/module3/bank0/eeprom/pages'
    assert bank_pages_root(3, 0) == native
    host_link.symlink_to(modsim_root)
    assert (bank_pages_root(3, 0), module_attr_path(3, 'hw_present')) == pmon_paths
    assert bank_pages_root(4, 0) == module_event_backend.HW_MODULES + '/module4/bank0/eeprom/pages'
    assert module_event_backend.path(module_event_backend.HW_CONFIG) == module_event_backend.HW_CONFIG
    host_link.unlink()
    assert bank_pages_root(3, 0) == native
    notice.assert_called_once()


@pytest.mark.parametrize('content', ['', '3,', '3,bad', '-1'])
def test_invalid_module_selection_is_rejected_in_pmon(modsim_root, content):
    selection = modsim_root / 'eeprom-modules'
    selection.write_text(content)
    with pytest.raises(ValueError, match=f'Invalid Modsim module selection in {re.escape(str(selection))}'):
        module_pages_root(3)
    with pytest.raises(ValueError, match=re.escape(str(selection))):
        module_attr_path(3, 'hw_present')


@pytest.mark.parametrize(('marker_state', 'selection', 'message'), [
    ('missing', '3', 'missing its session marker'),
    ('writable', '3', 'Invalid Modsim session marker'),
    ('symlink', '3', 'Invalid Modsim session marker'),
    ('valid', None, 'missing its module selection'),
    ('valid', '3,', 'Invalid Modsim module selection'),
])
def test_host_refuses_incomplete_session(modsim_root, monkeypatch, marker_state, selection, message):
    monkeypatch.delenv(module_event_backend.MODSIM_ENV)
    monkeypatch.setattr(module_event_backend.utils, 'is_host', lambda: True)
    monkeypatch.setattr(module_event_backend, 'MODSIM_HOST_TARGET', re.compile(re.escape(str(modsim_root))))
    (modsim_root.parent / 'host-eeprom').symlink_to(modsim_root)
    marker = modsim_root / 'session'
    if marker_state == 'symlink':
        marker.symlink_to(modsim_root / 'eeprom-modules')
    elif marker_state != 'missing':
        marker.write_text('modsim\n')
        if marker_state == 'writable':
            marker.chmod(0o666)
    if selection is not None:
        (modsim_root / 'eeprom-modules').write_text(selection)
    with pytest.raises(ValueError, match=message):
        module_pages_root(3)


def test_host_rejects_link_to_unexpected_location(modsim_root, monkeypatch):
    monkeypatch.delenv(module_event_backend.MODSIM_ENV)
    monkeypatch.setattr(module_event_backend.utils, 'is_host', lambda: True)
    host_link = modsim_root.parent / 'host-eeprom'
    host_link.symlink_to(modsim_root)
    with pytest.raises(ValueError, match='must point to the pmon session'):
        bank_pages_root(3, 0)


@pytest.mark.parametrize('value', ['0', '../sonic-modsim'])
def test_only_explicit_opt_in_enables_modsim(modsim_root, monkeypatch, value):
    monkeypatch.setenv(module_event_backend.MODSIM_ENV, value)
    assert module_event_backend.path(module_event_backend.HW_CONFIG) == module_event_backend.HW_CONFIG


def test_writable_modsim_directory_is_rejected(modsim_root):
    modsim_root.chmod(0o770)
    with pytest.raises(ValueError, match='mode 0700'):
        module_event_backend.path(module_event_backend.HW_CONFIG)


def test_symlink_modsim_directory_is_rejected(modsim_root):
    modsim_root.rmdir()
    modsim_root.symlink_to(modsim_root.parent, target_is_directory=True)
    with pytest.raises(ValueError, match='mode 0700'):
        module_event_backend.path(module_event_backend.HW_CONFIG)


def test_modsim_module_nodes_use_native_poll_registration(modsim_root, monkeypatch):
    path = modsim_root / 'modules/module3/present'
    path.parent.mkdir(parents=True)
    path.write_text('1\n')
    native_poll = Mock()
    monkeypatch.setattr(select, 'poll', lambda: native_poll)
    port = Mock(sdk_index=3)
    port.get_fd.side_effect = lambda name: open(module_attr_path(port.sdk_index, name))
    handler = Mock()
    handler.nodes_to_watch.return_value = [('present', True)]

    with ExitStack() as cleanup:
        registry = module_event.ModuleNodeRegistry()
        cleanup.callback(registry.close)
        assert registry.refresh(port, handler)
        fd, mask = native_poll.register.call_args.args
        assert fd.name == str(path)
        assert mask == select.POLLPRI | select.POLLERR
        assert registry.read(fd.fileno()).value == 1


def test_modsim_asic_readiness_uses_the_directory_watch(modsim_root):
    config = modsim_root / 'config'
    config.mkdir(parents=True)
    ready = config / 'asic1_ready'
    ready.write_text('1\n')
    with ExitStack() as cleanup:
        monitor = module_event.AsicEventMonitor(1)
        cleanup.callback(monitor.close)
        registry = module_event.ModuleNodeRegistry()
        cleanup.callback(registry.close)
        registry.watch_readable_fd(monitor.fileno())
        assert monitor.read_transitions() == []
        assert monitor.is_ready(0)

        ready.write_text('0\n')
        assert registry.poll(100) == [monitor.fileno()]
        assert monitor.read_transitions() == [(0, False)]
