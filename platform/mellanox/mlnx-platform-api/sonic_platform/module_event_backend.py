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
"""Select hardware or Modsim paths for module events.

The lab launcher sets SONIC_MODSIM=1 in xcvrd's environment and prepares the
private /run/sonic-modsim directory inside pmon before starting xcvrd. It mounts
the FUSE filesystem at /run/sonic-modsim/modules. The existing ASIC directory
watch uses ordinary asicN_ready files under /run/sonic-modsim/config.
For EEPROM sessions the launcher also publishes a host link to the pmon
session. The same SDK slot selection applies in both namespaces.

The FUSE module nodes follow sysfs semantics: a newly opened watch reports an
initial notification, and later changes wake poll() with POLLPRI | POLLERR
until a read from offset zero acknowledges them for that open file. Use direct
I/O for these nodes so each read reaches Modsim.
"""

import os
import re
import stat
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from sonic_py_common.logger import Logger

from . import utils


logger = Logger()
MODSIM_ENV = 'SONIC_MODSIM'
MODSIM_ROOT = '/run/sonic-modsim'
MODSIM_HOST_EEPROM = '/run/sonic-modsim-eeprom'
MODSIM_HOST_TARGET = re.compile(r'/proc/(?:[2-9]|[1-9][0-9]+)/root/run/sonic-modsim')
MODSIM_OWNER_UID = 0
HW_CONFIG = '/var/run/hw-management/config'
HW_MODULES = '/sys/module/sx_core/asic0'
ASIC_READY_FILE = re.compile(r'asic[0-9]+_ready')
MODULE_DIR = re.compile(re.escape(HW_MODULES) + r'/module([0-9]+)')
EEPROM_ROOT = re.compile(MODULE_DIR.pattern + r'/((?:bank[0-9]+/)?eeprom/pages)')
SIMULATED_ATTRIBUTES = frozenset((
    'control', 'frequency', 'frequency_support', 'hw_present', 'hw_reset',
    'interrupt', 'power_good', 'power_limit', 'power_mode', 'power_mode_policy',
    'power_on', 'present', 'reset', 'status', 'statuserror',
))


@lru_cache(maxsize=1)
def _uses_hardware_paths():
    """Cache the routing decision for containers that did not opt in."""
    return os.environ.get(MODSIM_ENV) != '1' and not utils.is_host()


def _validate_root(root):
    directory = os.lstat(root)
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != MODSIM_OWNER_UID
            or stat.S_IMODE(directory.st_mode) != 0o700):
        raise ValueError(f'{root} must be a root-owned directory with mode 0700')
    return root


@lru_cache(maxsize=1)
def _modsim_root():
    """Check the explicit pmon opt-in once per xcvrd process."""
    if os.environ.get(MODSIM_ENV) != '1':
        return None
    return _validate_root(MODSIM_ROOT)


def _host_modsim_root():
    """Resolve the current session without caching across a host start or stop."""
    if os.geteuid() != MODSIM_OWNER_UID:
        return None
    try:
        link = os.lstat(MODSIM_HOST_EEPROM)
    except FileNotFoundError:
        return None
    try:
        if not stat.S_ISLNK(link.st_mode) or link.st_uid != MODSIM_OWNER_UID:
            raise ValueError(f'{MODSIM_HOST_EEPROM} must be a root-owned symlink')
        root = os.readlink(MODSIM_HOST_EEPROM)
        if not MODSIM_HOST_TARGET.fullmatch(root):
            raise ValueError(f'{MODSIM_HOST_EEPROM} must point to the pmon session')
        _validate_root(root)
    except FileNotFoundError as error:
        # A published link still claims the route even if pmon has exited.
        raise ValueError(f'Modsim host route is unavailable: {MODSIM_HOST_EEPROM}') from error
    marker = os.path.join(root, 'session')
    try:
        marker_info = os.lstat(marker)
    except FileNotFoundError as error:
        raise ValueError(f'Modsim host route is missing its session marker: {marker}') from error
    if (not stat.S_ISREG(marker_info.st_mode) or marker_info.st_uid != MODSIM_OWNER_UID
            or marker_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise ValueError(f'Invalid Modsim session marker: {marker}')
    return root


@lru_cache(maxsize=1)
def _log_host_routing(root):
    logger.log_notice(f'Modsim host routing is active for selected modules in {root}')


def _read_module_selection(root):
    path = os.path.join(root, 'eeprom-modules')
    try:
        with open(path, encoding='ascii') as selection:
            slots = [index.strip() for index in selection.read().split(',')]
            if not all(index.isdecimal() for index in slots):
                raise ValueError('expected comma-separated SDK module indices')
            return frozenset(int(index) for index in slots)
    except FileNotFoundError:
        return None
    except ValueError as error:
        raise ValueError(f'Invalid Modsim module selection in {path}: {error}') from error


@lru_cache(maxsize=1)
def _local_module_selection(root):
    return _read_module_selection(root)


_host_write_route = ContextVar('host_write_route', default=None)


def _host_module_root(index):
    pinned = _host_write_route.get()
    if pinned is not None and pinned[0] == index:
        return pinned[1]
    root = _host_modsim_root()
    if root is None:
        return None
    selected = _read_module_selection(root)
    if selected is None:
        raise ValueError(f'Modsim host route is missing its module selection: {root}/eeprom-modules')
    if index not in selected:
        return None
    _log_host_routing(root)
    return root


@contextmanager
def pin_eeprom_write(index):
    """Keep all pages, protection checks and retries on the same host route."""
    if _uses_hardware_paths() or _modsim_root() is not None:
        # Container routing is already fixed for the lifetime of the process.
        yield
        return
    token = _host_write_route.set((index, _host_module_root(index)))
    try:
        yield
    finally:
        _host_write_route.reset(token)


def _module_path(hw_path, index, relative, allow_event_only=False):
    root = _modsim_root()
    if root is None:
        root = _host_module_root(int(index))
        if root is None:
            return hw_path
    else:
        selected = _local_module_selection(root)
        if selected is None:
            if not allow_event_only:
                return hw_path
        elif int(index) not in selected:
            return hw_path
    return os.path.join(root, 'modules', f'module{index}', relative)


def path(hw_path):
    """Resolve a module attribute or ASIC readiness path."""
    if _uses_hardware_paths():
        return hw_path

    directory, name = os.path.split(hw_path)
    if name in SIMULATED_ATTRIBUTES:
        module = MODULE_DIR.fullmatch(directory)
        if module is not None:
            return _module_path(hw_path, module[1], name, allow_event_only=True)

    if hw_path == HW_CONFIG or (directory == HW_CONFIG and ASIC_READY_FILE.fullmatch(name)):
        root = _modsim_root()
        if root is not None and (_local_module_selection(root) is None
                                 or os.path.isfile(os.path.join(root, 'simx.json'))):
            config = os.path.join(root, 'config')
            return config if hw_path == HW_CONFIG else os.path.join(config, name)
    return hw_path


def eeprom_path(hw_path):
    """Resolve a banked or unbanked EEPROM root for a selected SDK slot."""
    if _uses_hardware_paths():
        return hw_path

    match = EEPROM_ROOT.fullmatch(hw_path)
    if match is not None:
        # A selected slot keeps routing to FUSE when its nodes are absent.
        return _module_path(hw_path, match[1], match[2])
    return hw_path
