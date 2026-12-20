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

"""Unit tests for the size-based rotation of the MFT logs."""

import gzip
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mellanox_fw_manager import log_rotate


def _read(path):
    opener = gzip.open if path.endswith('.gz') else open
    with opener(path, 'rt') as f:
        return f.read()


class TestRotateIfNeeded:
    @pytest.fixture
    def log_dir(self, tmp_path):
        path = tmp_path / 'logs'
        path.mkdir()
        return path

    def test_defaults_are_5mb_and_10_archives(self):
        assert log_rotate.MAX_BYTES == 5 * 1024 * 1024
        assert log_rotate.BACKUPS == 10

    def test_missing_or_empty_file_is_not_rotated(self, log_dir):
        path = str(log_dir / 'x.log')
        assert not log_rotate.rotate_if_needed(path, incoming=100, max_bytes=10)
        open(path, 'w').close()
        assert not log_rotate.rotate_if_needed(path, incoming=100, max_bytes=10)
        assert os.listdir(log_dir) == ['x.log']

    def test_rotates_only_when_the_write_would_pass_the_limit(self, log_dir):
        path = str(log_dir / 'x.log')
        with open(path, 'w') as f:
            f.write('a' * 6)
        assert not log_rotate.rotate_if_needed(path, incoming=4, max_bytes=10)
        assert log_rotate.rotate_if_needed(path, incoming=5, max_bytes=10)
        assert not os.path.exists(path)
        assert _read(path + '.1') == 'a' * 6

    def test_first_archive_is_plain_the_rest_compressed(self, log_dir):
        path = str(log_dir / 'x.log')
        for content in ('first', 'second', 'third'):
            with open(path, 'w') as f:
                f.write(content)
            log_rotate.rotate(path, backups=10)
        assert sorted(os.listdir(log_dir)) == ['x.log.1', 'x.log.2.gz', 'x.log.3.gz']
        assert _read(path + '.1') == 'third'
        assert _read(path + '.2.gz') == 'second'
        assert _read(path + '.3.gz') == 'first'

    def test_oldest_archive_is_dropped(self, log_dir):
        path = str(log_dir / 'x.log')
        for index in range(5):
            with open(path, 'w') as f:
                f.write(str(index))
            log_rotate.rotate(path, backups=3)
        assert sorted(os.listdir(log_dir)) == ['x.log.1', 'x.log.2.gz', 'x.log.3.gz']
        assert [_read(log_rotate.archive_path(path, i)) for i in (1, 2, 3)] == ['4', '3', '2']

    def test_single_archive(self, log_dir):
        path = str(log_dir / 'x.log')
        for content in ('old', 'new'):
            with open(path, 'w') as f:
                f.write(content)
            log_rotate.rotate(path, backups=1)
        assert os.listdir(log_dir) == ['x.log.1']
        assert _read(path + '.1') == 'new'
