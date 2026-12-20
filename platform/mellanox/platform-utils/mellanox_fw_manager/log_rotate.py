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

"""
Size-based rotation of the MFT logs.

mft_log rotates a file under the same lock it writes it with, so a rotation
never splits or loses a record. The archives follow the SONiC logrotate
naming with delaycompress: <log>.1 is plain, <log>.2.gz and up are
compressed. SONiC's logrotate deletes every *.1.gz under /var/log, and its
/var/log space guard frees space by deleting numbered archives; these names
stay clear of the first and inside the second.
"""

import gzip
import os
import shutil
from typing import Optional

MAX_BYTES = 5 * 1024 * 1024
BACKUPS = 10


def rotate_if_needed(path: str, incoming: int = 0, max_bytes: Optional[int] = None,
                     backups: Optional[int] = None) -> bool:
    """
    Rotate path if appending `incoming` bytes would take it past max_bytes.

    The caller holds the file's lock. A record larger than max_bytes is not
    split: it goes whole into a fresh file.

    Returns:
        True if the file was rotated
    """
    max_bytes = MAX_BYTES if max_bytes is None else max_bytes
    backups = BACKUPS if backups is None else backups
    try:
        size = os.path.getsize(path)
    except FileNotFoundError:
        return False
    if size == 0 or size + incoming <= max_bytes:
        return False
    rotate(path, backups)
    return True


def rotate(path: str, backups: int) -> None:
    """Shift the archives of path by one, dropping the oldest, and move path to <path>.1."""
    _remove(archive_path(path, backups))
    for index in range(backups - 1, 1, -1):
        _rename(archive_path(path, index), archive_path(path, index + 1))
    first = archive_path(path, 1)
    if backups > 1 and os.path.exists(first):
        _compress(first, archive_path(path, 2))
    os.replace(path, first)


def archive_path(path: str, index: int) -> str:
    """<path>.1 stays plain (delaycompress): SONiC's logrotate deletes any *.1.gz."""
    return f'{path}.{index}' if index == 1 else f'{path}.{index}.gz'


def _compress(src: str, dst: str) -> None:
    """Gzip src into dst, at gzip's own default level of 6, and remove src."""
    # Through a .tmp, so a crash never leaves a half-written file under an archive name.
    tmp = f'{dst}.tmp'
    with open(src, 'rb') as fin, gzip.open(tmp, 'wb', compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout)
    os.replace(tmp, dst)
    os.remove(src)


def _remove(path: str) -> None:
    """Remove path; a missing archive is normal until the file has rotated `backups` times."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def _rename(src: str, dst: str) -> None:
    """Rename src to dst, replacing dst; a missing src is skipped, as in _remove."""
    try:
        os.replace(src, dst)
    except FileNotFoundError:
        pass
