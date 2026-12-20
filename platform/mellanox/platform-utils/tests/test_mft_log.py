#!/usr/bin/env python3
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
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

"""Unit tests for the MFT command log."""

import glob
import gzip
import multiprocessing
import os
import re
import subprocess
import sys
from unittest import mock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mellanox_fw_manager import log_rotate, mft_log, vmod
from mellanox_fw_manager.bluefield_manager import BluefieldFirmwareManager
from mellanox_fw_manager.firmware_coordinator import FirmwareCoordinator
from mellanox_fw_manager.platform_utils import run_command
from mellanox_fw_manager.spectrum_manager import SpectrumFirmwareManager

STEM = r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}[+-]\d\d:\d\d mellanox-fw-manager\[\d+\]: '


def _log(name='asic0'):
    with open(mft_log.log_path(name)) as f:
        return f.read()


def _completed(stdout='', stderr='', returncode=0):
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr=stderr)


class TestRecord:
    def test_command_with_stdout_and_stderr(self):
        result = run_command(['sh', '-c', 'echo out1; echo out2; echo err >&2; exit 3'],
                             log_name='asic0', capture_output=True, text=True)
        assert result.returncode == 3
        lines = _log().splitlines()
        site = r'test_mft_log\.py:\d+ \(test_command_with_stdout_and_stderr\)'
        assert re.fullmatch(STEM + site + r' >>> sh -c echo out1; echo out2; echo err >&2; exit 3', lines[0])
        assert re.fullmatch(STEM + site + r' <<< rc=3 \(\d+\.\d\d s\)', lines[1])
        assert lines[2:] == ['--- stdout', 'out1', 'out2', '--- stderr', 'err']

    def test_both_streams_empty(self):
        run_command(['true'], log_name='asic0', capture_output=True, text=True)
        assert _log().splitlines()[2:] == ['--- stdout: (empty)', '--- stderr: (empty)']

    def test_streams_not_captured(self):
        run_command(['true'], log_name='asic0')
        assert _log().splitlines()[2:] == ['--- stdout: (not captured)', '--- stderr: (not captured)']

    def test_bytes_output(self):
        run_command(['sh', '-c', 'echo out'], log_name='asic0', capture_output=True)
        assert _log().splitlines()[2:4] == ['--- stdout', 'out']

    def test_env_shows_only_what_the_command_adds(self):
        env = dict(os.environ, FW_COMPS_DEBUG='1', FLASH_ACCESS_DEBUG='1')
        run_command(['true'], log_name='asic0', env=env)
        run_command(['true'], log_name='asic0', env=dict(os.environ))
        commands = [line.split(' >>> ')[1] for line in _log().splitlines() if ' >>> ' in line]
        assert commands == ['FLASH_ACCESS_DEBUG=1 FW_COMPS_DEBUG=1 true', 'true']

    def test_command_that_cannot_run(self):
        with pytest.raises(FileNotFoundError):
            run_command(['/no/such/command'], log_name='asic0', capture_output=True, text=True)
        lines = _log().splitlines()
        assert lines[0].endswith(' >>> /no/such/command')
        assert re.search(r' <<< failed \(\d+\.\d\d s\): FileNotFoundError: ', lines[1])
        assert len(lines) == 2

    def test_check_failure_keeps_rc_and_output(self):
        with pytest.raises(subprocess.CalledProcessError):
            run_command(['sh', '-c', 'echo busy >&2; exit 2'], log_name='asic0',
                        capture_output=True, text=True, check=True)
        lines = _log().splitlines()
        assert re.search(r' <<< rc=2 \(', lines[1])
        assert lines[2:] == ['--- stdout: (empty)', '--- stderr', 'busy']

    def test_terminal_output_is_cleaned(self):
        output = '\x1b[1mBold\x1b[0m\r\n10%\r50%\r100%\nab\bc  \n\n'
        assert mft_log._clean(output) == 'Bold\n100%\nac'

    def test_no_log_name_writes_nothing(self, mft_log_dir):
        run_command(['true'], capture_output=True, text=True)
        assert not mft_log_dir.exists()

    def test_write_failure_does_not_change_the_result(self, tmp_path):
        logger = mock.MagicMock()
        blocker = tmp_path / 'file'
        blocker.write_text('')
        with mock.patch.object(mft_log, 'LOG_DIR', str(blocker / 'mft')):
            result = run_command(['sh', '-c', 'exit 4'], logger=logger, log_name='asic0')
        assert result.returncode == 4
        assert 'Cannot write' in logger.warning.call_args[0][0]
        logger.error.assert_not_called()


class TestCallSite:
    @mock.patch('mellanox_fw_manager.platform_utils.subprocess.run')
    def test_manager_call_names_the_manager_method(self, mock_run):
        mock_run.return_value = _completed()
        with mock.patch.object(SpectrumFirmwareManager, '_initialize_asic'):
            manager = SpectrumFirmwareManager(asic_index=1, pci_id='0000:02:00.0', asic_type='SPC6')
        manager.clear_semaphore()
        assert re.search(r': firmware_base\.py:\d+ \(clear_semaphore\) >>> /usr/bin/flint ', _log('asic1'))

    @mock.patch('mellanox_fw_manager.platform_utils.subprocess.run')
    def test_vmod_call_names_the_vmod_function(self, mock_run):
        mock_run.return_value = _completed()
        vmod.get_hw_versions('0000:02:00.0', log_name='asic0')
        assert re.search(r': vmod\.py:\d+ \(get_hw_versions\) >>> flint -d 0000:02:00.0 --vmod ', _log())


class TestWhoWrites:
    @mock.patch('mellanox_fw_manager.platform_utils.subprocess.run')
    def test_spectrum_writes_its_asic_log(self, mock_run):
        mock_run.return_value = _completed()
        with mock.patch.object(SpectrumFirmwareManager, '_initialize_asic'):
            manager = SpectrumFirmwareManager(asic_index=1, pci_id='0000:02:00.0', asic_type='SPC6')
        assert manager.mft_log_name == 'asic1'
        manager._run_command(['flint', '-d', '0000:02:00.0', 'q'], capture_output=True, text=True)
        assert os.path.exists(mft_log.log_path('asic1'))

    @mock.patch('mellanox_fw_manager.platform_utils.subprocess.run')
    def test_bluefield_writes_nothing(self, mock_run, mft_log_dir):
        mock_run.return_value = _completed()
        with mock.patch.object(BluefieldFirmwareManager, '_initialize_asic'):
            manager = BluefieldFirmwareManager(asic_index=0, pci_id='0000:03:00.0', asic_type='BF3')
        assert manager.mft_log_name is None
        manager._run_command(['flint', '-d', '0000:03:00.0', 'q'], capture_output=True, text=True)
        manager.clear_semaphore()
        assert not mft_log_dir.exists()

    @pytest.mark.parametrize('asic_log, common_log', [('asic0', 'common'), (None, None)])
    @mock.patch('mellanox_fw_manager.firmware_coordinator.run_command')
    def test_mst_goes_to_the_common_log_with_the_asic_logs(self, mock_run, asic_log, common_log):
        mock_run.return_value = _completed()
        coordinator = FirmwareCoordinator.__new__(FirmwareCoordinator)
        coordinator.logger = mock.MagicMock()
        coordinator.ignore_mst_start_failure = False
        coordinator.managers = [mock.MagicMock(mft_log_name=asic_log)]
        coordinator._start_mst()
        coordinator._stop_mst()
        assert [c.kwargs['log_name'] for c in mock_run.call_args_list] == [common_log, common_log]


def _write_records(writer, count, size):
    for index in range(count):
        mft_log.write('asic0', f'BEGIN {writer} {index}\n{"x" * size}\nEND {writer} {index}\n')


class TestConcurrency:
    def test_parallel_writers_with_rotation_keep_every_record_whole(self, mft_log_dir, monkeypatch):
        writers, count, size = 4, 30, 4000
        monkeypatch.setattr(log_rotate, 'MAX_BYTES', 50000)
        monkeypatch.setattr(log_rotate, 'BACKUPS', 1000)
        context = multiprocessing.get_context('fork')
        processes = [context.Process(target=_write_records, args=(writer, count, size)) for writer in range(writers)]
        for process in processes:
            process.start()
        for process in processes:
            process.join(timeout=60)
            assert process.exitcode == 0

        record_re = re.compile(r'BEGIN (\d+) (\d+)\nx{%d}\nEND \1 \2\n' % size)
        seen = []
        for path in glob.glob(f'{mft_log.log_path("asic0")}*'):
            opener = gzip.open if path.endswith('.gz') else open
            with opener(path, 'rt') as f:
                content = f.read()
            # A file is a sequence of whole records, nothing between or after them.
            assert record_re.sub('', content) == ''
            seen += [(int(w), int(i)) for w, i in record_re.findall(content)]
        assert sorted(seen) == [(w, i) for w in range(writers) for i in range(count)]
        assert os.path.exists(mft_log.log_path('asic0') + '.1')
        assert os.path.exists(mft_log.lock_path('asic0'))
