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
Full output of the MFT commands run for the ASIC firmware.

Syslog keeps its one line per command. The command line, return code,
duration, stdout and stderr go to a file per ASIC, and to a common file for
the commands not tied to one ASIC (mst):

    /var/log/mellanox/mft/mlnx-fw.asic<N>.log
    /var/log/mellanox/mft/mlnx-fw.common.log

Several processes write the same file: the per-ASIC workers, and a --status
from syncd.sh that can run during a burn, or one per ASIC on a multi-ASIC
system. A command's record is written in one go under a lock file of its
own, held for the write and the rotation only, never while the command runs.
"""

import fcntl
import logging
import os
import re
import subprocess
import sys
from datetime import datetime
from typing import List, Optional

from . import log_rotate

LOG_DIR = '/var/log/mellanox/mft'
LOCK_DIR = '/run/lock'
COMMON = 'common'
# The syslog tag of mlnx-fw-manager, so one grep finds a process in both.
SYSLOG_IDENT = 'mellanox-fw-manager'

_ANSI_ESCAPE_RE = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')
_PASSTHROUGH = set()


def asic(asic_index: int) -> str:
    """The log name of an ASIC."""
    return f'asic{asic_index}'


def log_path(name: str) -> str:
    """The log file of `name`. The dump flattens /var/log, so the name must be unique on its own."""
    return os.path.join(LOG_DIR, f'mlnx-fw.{name}.log')


def lock_path(name: str) -> str:
    """The lock file of the log `name`: a file of its own, as rotation renames the log under the lock."""
    return os.path.join(LOCK_DIR, f'mlnx-fw.{name}.lock')


def passthrough(func):
    """Mark a function that only forwards to run_command: a record names its caller instead."""
    _PASSTHROUGH.add(func.__code__)
    return func


def record_command(name: str, cmd: List[str], env: Optional[dict], started: datetime, duration: float,
                   result: Optional[subprocess.CompletedProcess] = None, error: Optional[Exception] = None,
                   logger: Optional[logging.Logger] = None) -> None:
    """
    Write the record of a finished command to the log `name`.

    A failure to write is logged and never reaches the caller: the log must
    not change what the command returned.
    """
    try:
        write(name, command_record(cmd, env, started, duration, result, error))
    except Exception as e:
        (logger or logging.getLogger()).warning(f"Cannot write {log_path(name)}: {e}")


def command_record(cmd: List[str], env: Optional[dict], started: datetime, duration: float,
                   result: Optional[subprocess.CompletedProcess] = None,
                   error: Optional[Exception] = None) -> str:
    """
    The record of a finished command:

        <start> mellanox-fw-manager[<pid>]: <file>:<line> (<function>) >>> <env> <command>
        <end> mellanox-fw-manager[<pid>]: <file>:<line> (<function>) <<< rc=<rc> (<duration> s)
        --- stdout
        <stdout>
        --- stderr: (empty)

    check=True raises CalledProcessError, which carries the return code and
    output; any other error is recorded instead of them.
    """
    finished = datetime.now().astimezone()
    stem = f'{SYSLOG_IDENT}[{os.getpid()}]: {_call_site()}'
    lines = [f'{_timestamp(started)} {stem} >>> {_env_prefix(env)}{" ".join(cmd)}']
    if error is not None and not isinstance(error, subprocess.CalledProcessError):
        lines.append(f'{_timestamp(finished)} {stem} <<< failed ({duration:.2f} s): '
                     f'{type(error).__name__}: {error}')
    else:
        done = result if result is not None else error
        lines.append(f'{_timestamp(finished)} {stem} <<< rc={done.returncode} ({duration:.2f} s)')
        lines += _stream('stdout', done.stdout)
        lines += _stream('stderr', done.stderr)
    return '\n'.join(lines) + '\n'


def write(name: str, record: str) -> None:
    """Append a record to the log `name` under its lock, rotating the file first if it is full."""
    path = log_path(name)
    data = record.encode(errors='replace')
    os.makedirs(LOG_DIR, exist_ok=True)
    fd = os.open(lock_path(name), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        log_rotate.rotate_if_needed(path, len(data))
        with open(path, 'ab') as f:
            f.write(data)
    finally:
        # Closing the lock file releases the lock.
        os.close(fd)


def _call_site() -> str:
    """file:line (function) of the code that asked for the command, past this module and the passthroughs."""
    frame = sys._getframe(1)
    while frame and (frame.f_globals.get('__name__') == __name__ or frame.f_code in _PASSTHROUGH):
        frame = frame.f_back
    if not frame:
        return '?'
    code = frame.f_code
    return f'{os.path.basename(code.co_filename)}:{frame.f_lineno} ({code.co_name})'


def _timestamp(moment: datetime) -> str:
    # The syslog format: 2026-11-27T01:41:19.060858+00:00
    return moment.isoformat(timespec='microseconds')


def _env_prefix(env: Optional[dict]) -> str:
    # Only what the command gets on top of our environment, such as the MFT debug flags.
    if not env:
        return ''
    changed = [f'{key}={value}' for key, value in sorted(env.items()) if os.environ.get(key) != value]
    return ' '.join(changed) + ' ' if changed else ''


def _stream(label: str, data) -> List[str]:
    """The lines of one stream; None means the caller did not capture it, so it went to the console."""
    if data is None:
        return [f'--- {label}: (not captured)']
    text = _clean(data)
    if not text:
        return [f'--- {label}: (empty)']
    return [f'--- {label}', text]


def _clean(data) -> str:
    """Output as a terminal would show it: no escape codes, and a redrawn line in its last state."""
    if isinstance(data, bytes):
        data = data.decode(errors='replace')
    elif not isinstance(data, str):
        data = str(data)
    # 1. Drop colour codes: '\x1b[32mPASS\x1b[0m' -> 'PASS'.
    lines = []
    for line in _ANSI_ESCAPE_RE.sub('', data).split('\n'):
        # 2. Keep the last redraw of a line: '10%\r100%' -> '100%'.
        #    Bytes output only: text=True has already turned each \r into a newline.
        segments = [segment for segment in line.split('\r') if segment]
        # 3. Replay backspaces, each one erasing the character before it: '0%\b\b50%' -> '50%'.
        chars = []
        for char in segments[-1] if segments else '':
            if char == '\b':
                if chars:
                    chars.pop()
            else:
                chars.append(char)
        lines.append(''.join(chars).rstrip())
    return '\n'.join(lines).strip('\n')
