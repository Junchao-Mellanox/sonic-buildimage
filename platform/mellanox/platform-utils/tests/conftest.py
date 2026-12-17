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

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mellanox_fw_manager import mft_log


@pytest.fixture(autouse=True)
def mft_log_dir(tmp_path, monkeypatch):
    """Keep the MFT logs of the code under test out of /var/log and /run/lock."""
    log_dir = tmp_path / 'mft'
    lock_dir = tmp_path / 'lock'
    lock_dir.mkdir()
    monkeypatch.setattr(mft_log, 'LOG_DIR', str(log_dir))
    monkeypatch.setattr(mft_log, 'LOCK_DIR', str(lock_dir))
    return log_dir
