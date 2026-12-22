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
#############################################################################
# Mellanox
#
# Module contains an implementation of SONiC Platform Base API and
# provides cable cartridge inventory information from IPMI FRU EEPROMs.
#
#############################################################################

from datetime import datetime, timedelta

from sonic_platform_base.cable_cartridge_base import CableCartridgeBase
from sonic_py_common.logger import Logger

logger = Logger()

CARTRIDGE_COUNTER_FILE = '/var/run/hw-management/config/cartridge_counter'
CARTRIDGE_EEPROM_PATH_TEMPLATE = '/var/run/hw-management/eeprom/cable_cartridge{}_eeprom'
NOT_AVAILABLE = 'N/A'

IPMI_FRU_FORMAT_VERSION = 0x01
IPMI_FRU_END_OF_FIELDS = 0xC1
IPMI_FRU_COMMON_HEADER_LEN = 8
IPMI_FRU_EPOCH = datetime(1996, 1, 1, 0, 0, 0)
_BCD_PLUS_CHARS = '0123456789 -.???'


def _verify_checksum(buf, name):
    if (sum(buf) & 0xFF) != 0:
        raise ValueError("Invalid {} checksum".format(name))


def _extract_area(data, offset, min_header_len, area_name):
    if offset < IPMI_FRU_COMMON_HEADER_LEN or offset + 2 > len(data):
        raise ValueError("Missing or out-of-bounds {}".format(area_name))
    if (data[offset] & 0x0F) != IPMI_FRU_FORMAT_VERSION:
        raise ValueError("Unsupported {} format version: 0x{:02x}".format(area_name, data[offset]))
    area_len = data[offset + 1] * 8
    if area_len < max(8, min_header_len + 1) or offset + area_len > len(data):
        raise ValueError("Invalid {} length: {}".format(area_name, area_len))
    area = data[offset:offset + area_len]
    _verify_checksum(area, area_name)
    return area


def _iter_fru_fields(area, start_offset):
    end = len(area) - 1
    pos = start_offset
    while pos < end:
        tl = area[pos]
        if tl == IPMI_FRU_END_OF_FIELDS:
            break
        type_code = (tl >> 6) & 0x03
        length = tl & 0x3F
        pos += 1
        if pos + length > end:
            raise ValueError("FRU field exceeds area bounds")
        yield type_code, area[pos:pos + length]
        pos += length


def _decode_fru_text(type_code, raw):
    if not raw:
        return ''
    if type_code == 0x02:
        chars = []
        for i in range(0, len(raw), 3):
            chunk = raw[i:i + 3]
            bits = int.from_bytes(chunk, 'little')
            num_chars = (len(chunk) * 8) // 6
            for j in range(num_chars):
                chars.append(chr(((bits >> (6 * j)) & 0x3F) + 0x20))
        return ''.join(chars).rstrip('\x00').strip()
    if type_code == 0x01:
        chars = []
        for byte in raw:
            chars.append(_BCD_PLUS_CHARS[(byte >> 4) & 0x0F])
            chars.append(_BCD_PLUS_CHARS[byte & 0x0F])
        return ''.join(chars).strip()
    return raw.decode('ascii', errors='replace').rstrip('\x00').strip()


def parse_ipmi_fru(data):
    """Parse raw IPMI FRU v1.0 binary EEPROM bytes into cartridge inventory fields.

    Returns a dict with keys: slot_id, tray_id, serial_number, part_number,
    manufacture_date. Raises ValueError on malformed or incomplete FRU data.
    """
    if len(data) < IPMI_FRU_COMMON_HEADER_LEN:
        raise ValueError("FRU EEPROM too short ({} bytes)".format(len(data)))
    if (data[0] & 0x0F) != IPMI_FRU_FORMAT_VERSION:
        raise ValueError("Unsupported FRU Common Header version: 0x{:02x}".format(data[0]))
    _verify_checksum(data[:IPMI_FRU_COMMON_HEADER_LEN], "Common Header")

    chassis_offset = data[2] * 8
    board_offset = data[3] * 8

    chassis_area = _extract_area(data, chassis_offset, 3, "Chassis Info Area")
    chassis_fields = list(_iter_fru_fields(chassis_area, 3))
    if len(chassis_fields) < 3:
        raise ValueError("Missing FRU Chassis Custom Info field")
    custom_bytes = chassis_fields[2][1]
    if len(custom_bytes) < 4:
        raise ValueError("FRU Chassis Custom Info too short ({} bytes)".format(len(custom_bytes)))
    slot_id = str(custom_bytes[2])
    tray_id = str(custom_bytes[3])

    board_area = _extract_area(data, board_offset, 6, "Board Info Area")
    mfg_minutes = board_area[3] | (board_area[4] << 8) | (board_area[5] << 16)
    if mfg_minutes > 0:
        manufacture_date = (IPMI_FRU_EPOCH + timedelta(minutes=mfg_minutes)).strftime('%m/%d/%y - %H:%M:%S')
    else:
        manufacture_date = NOT_AVAILABLE

    board_fields = list(_iter_fru_fields(board_area, 6))
    if len(board_fields) < 3:
        raise ValueError("Missing FRU Board Serial Number field")
    serial_number = _decode_fru_text(*board_fields[2])
    if not serial_number:
        raise ValueError("Empty FRU Board Serial Number")

    part_number = NOT_AVAILABLE
    if len(board_fields) >= 4:
        decoded_pn = _decode_fru_text(*board_fields[3])
        if decoded_pn:
            part_number = decoded_pn

    return {
        'slot_id': slot_id,
        'tray_id': tray_id,
        'serial_number': serial_number,
        'part_number': part_number,
        'manufacture_date': manufacture_date,
    }


class CableCartridge(CableCartridgeBase):
    """Mellanox passive rack cable cartridge backed by hw-management IPMI FRU EEPROM."""

    def __init__(self, index):
        super(CableCartridge, self).__init__()
        self._index = index + 1
        self._name = 'cartridge{}'.format(self._index)
        self._eeprom_path = CARTRIDGE_EEPROM_PATH_TEMPLATE.format(self._index)
        self._presence = False
        self._slot = NOT_AVAILABLE
        self._tray = NOT_AVAILABLE
        self._serial = NOT_AVAILABLE
        self._part_number = NOT_AVAILABLE
        self._manufacture_date = NOT_AVAILABLE
        self._read_eeprom()

    def _read_eeprom(self):
        try:
            with open(self._eeprom_path, 'rb') as fp:
                raw = fp.read()
        except FileNotFoundError:
            logger.log_info(
                "Cable cartridge {} EEPROM not present at {}; marking Not Present".format(
                    self._index, self._eeprom_path
                )
            )
            return
        except OSError as err:
            logger.log_warning(
                "Failed to parse cable cartridge {} IPMI FRU EEPROM at {}: {}".format(
                    self._index, self._eeprom_path, err
                )
            )
            return

        try:
            parsed = parse_ipmi_fru(raw)
        except ValueError as err:
            logger.log_warning(
                "Failed to parse cable cartridge {} IPMI FRU EEPROM at {}: {}".format(
                    self._index, self._eeprom_path, err
                )
            )
            return

        self._presence = True
        self._slot = parsed['slot_id']
        self._tray = parsed['tray_id']
        self._serial = parsed['serial_number']
        self._part_number = parsed['part_number']
        self._manufacture_date = parsed['manufacture_date']

    def get_name(self):
        return self._name

    def get_presence(self):
        return self._presence

    def get_serial(self):
        return self._serial

    def get_model(self):
        return self._part_number

    def get_revision(self):
        return NOT_AVAILABLE

    def get_status(self):
        return self._presence

    def get_position_in_parent(self):
        return self._index

    def is_replaceable(self):
        return False

    def get_slot(self):
        return self._slot

    def get_tray(self):
        return self._tray

    def get_manufacture_date(self):
        return self._manufacture_date
