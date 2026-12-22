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

from datetime import datetime
from unittest import mock

import pytest

from sonic_platform.cable_cartridge import (
    CableCartridge,
    IPMI_FRU_EPOCH,
    NOT_AVAILABLE,
    parse_ipmi_fru,
)


def _tl_field(payload, type_code=0x03):
    if isinstance(payload, str):
        payload = payload.encode('ascii')
    return bytes([(type_code << 6) | len(payload)]) + payload


def _pad_area(body):
    # Area length is in 8-byte multiples, including the trailing checksum byte.
    total_len = ((len(body) + 1 + 7) // 8) * 8
    area = bytearray(total_len)
    area[0] = 0x01
    area[1] = total_len // 8
    area[2:len(body)] = body[2:]
    area[-1] = (-sum(area[:-1])) & 0xFF
    return bytes(area)


def _build_fru_eeprom(
    serial='1783224040338',
    part_number='755-24972-0003-000',
    custom_bytes=b'\x01\x02\x00\x01',
    mfg_dt=datetime(2024, 8, 9, 7, 6, 0),
    include_custom=True,
    include_part_number=True,
    serial_type_code=0x03,
):
    chassis_body = bytearray([0x01, 0x00, 0x17])
    chassis_body += _tl_field('CHASSIS-PN')
    chassis_body += _tl_field('CHASSIS-SN')
    if include_custom:
        chassis_body += _tl_field(custom_bytes, type_code=0x00)
    chassis_body.append(0xC1)
    chassis_area = _pad_area(chassis_body)

    if mfg_dt is None:
        minutes = 0
    else:
        minutes = int((mfg_dt - IPMI_FRU_EPOCH).total_seconds() // 60)
    board_body = bytearray([
        0x01,
        0x00,
        0x19,
        minutes & 0xFF,
        (minutes >> 8) & 0xFF,
        (minutes >> 16) & 0xFF,
    ])
    board_body += _tl_field('NVIDIA')
    board_body += _tl_field('Cable Cartridge')
    board_body += _tl_field(serial, type_code=serial_type_code)
    if include_part_number:
        board_body += _tl_field(part_number)
    board_body += _tl_field('FRU-1')
    board_body.append(0xC1)
    board_area = _pad_area(board_body)

    chassis_offset = 1  # 8 bytes
    board_offset = chassis_offset + (len(chassis_area) // 8)
    header = bytearray([0x01, 0x00, chassis_offset, board_offset, 0x00, 0x00, 0x00, 0x00])
    header[7] = (-sum(header[:7])) & 0xFF

    eeprom = bytes(header) + chassis_area + board_area
    if len(eeprom) < 256:
        eeprom += b'\x00' * (256 - len(eeprom))
    return eeprom


def _encode_6bit_ascii(text):
    out = bytearray()
    vals = [(ord(ch) - 0x20) & 0x3F for ch in text]
    for i in range(0, len(vals), 4):
        group = vals[i:i + 4]
        bits = 0
        for idx, v in enumerate(group):
            bits |= v << (6 * idx)
        nbytes = (len(group) * 6 + 7) // 8
        out.extend(bits.to_bytes(nbytes, 'little'))
    return bytes(out)


class TestCableCartridge:
    def test_valid_fru_eeprom(self, tmp_path):
        eeprom_file = tmp_path / 'cable_cartridge1_eeprom'
        eeprom_file.write_bytes(_build_fru_eeprom())

        with mock.patch(
            'sonic_platform.cable_cartridge.CARTRIDGE_EEPROM_PATH_TEMPLATE',
            str(tmp_path / 'cable_cartridge{}_eeprom'),
        ):
            cartridge = CableCartridge(0)

        assert cartridge.get_name() == 'cartridge1'
        assert cartridge.get_presence() is True
        assert cartridge.get_status() is True
        assert cartridge.get_slot() == '0'
        assert cartridge.get_tray() == '1'
        assert cartridge.get_serial() == '1783224040338'
        assert cartridge.get_model() == '755-24972-0003-000'
        assert cartridge.get_manufacture_date() == '08/09/24 - 07:06:00'
        assert cartridge.get_revision() == NOT_AVAILABLE
        assert cartridge.get_position_in_parent() == 1
        assert cartridge.is_replaceable() is False

    def test_hex_slot_and_tray_converted_to_decimal(self):
        parsed = parse_ipmi_fru(_build_fru_eeprom(custom_bytes=b'\x00\x00\x0A\x10'))
        assert parsed['slot_id'] == '10'
        assert parsed['tray_id'] == '16'

    def test_unspecified_manufacture_date_and_missing_part_number(self):
        parsed = parse_ipmi_fru(
            _build_fru_eeprom(part_number='', mfg_dt=None)
        )
        assert parsed['manufacture_date'] == NOT_AVAILABLE
        assert parsed['part_number'] == NOT_AVAILABLE
        assert parsed['serial_number'] == '1783224040338'

    def test_6bit_ascii_serial_decoding(self):
        raw_6bit = _encode_6bit_ascii('SN123456')
        parsed = parse_ipmi_fru(_build_fru_eeprom(serial=raw_6bit, serial_type_code=0x02))
        assert parsed['serial_number'] == 'SN123456'

    def test_missing_eeprom_marks_not_present(self, tmp_path):
        with mock.patch(
            'sonic_platform.cable_cartridge.CARTRIDGE_EEPROM_PATH_TEMPLATE',
            str(tmp_path / 'cable_cartridge{}_eeprom'),
        ), mock.patch('sonic_platform.cable_cartridge.logger') as mock_logger:
            cartridge = CableCartridge(1)

        assert cartridge.get_name() == 'cartridge2'
        assert cartridge.get_presence() is False
        assert cartridge.get_status() is False
        assert cartridge.get_slot() == NOT_AVAILABLE
        assert cartridge.get_tray() == NOT_AVAILABLE
        assert cartridge.get_serial() == NOT_AVAILABLE
        assert cartridge.get_model() == NOT_AVAILABLE
        assert cartridge.get_manufacture_date() == NOT_AVAILABLE
        assert cartridge.get_position_in_parent() == 2
        mock_logger.log_info.assert_called_once()
        mock_logger.log_warning.assert_not_called()

    def test_unreadable_eeprom_logs_warning_and_marks_not_present(self):
        with mock.patch('builtins.open', side_effect=OSError('I/O error')), \
                mock.patch('sonic_platform.cable_cartridge.logger') as mock_logger:
            cartridge = CableCartridge(0)

        assert cartridge.get_presence() is False
        assert cartridge.get_serial() == NOT_AVAILABLE
        mock_logger.log_warning.assert_called_once()

    @pytest.mark.parametrize('corruptor', [
        lambda b: b[:4],  # truncated
        lambda b: bytes([0x02]) + b[1:],  # wrong version
        lambda b: bytes([b[0]]) + b[1:7] + bytes([(b[7] ^ 0xFF)]) + b[8:],  # bad header checksum
        lambda b: b[:10] + bytes([b[10] ^ 0xFF]) + b[11:],  # bad chassis checksum
        lambda b: b[:b[3] * 8 + 4] + bytes([b[b[3] * 8 + 4] ^ 0xFF]) + b[b[3] * 8 + 5:],  # bad board checksum
    ])
    def test_corrupt_eeprom_logs_warning_and_marks_not_present(self, tmp_path, corruptor):
        eeprom_file = tmp_path / 'cable_cartridge1_eeprom'
        eeprom_file.write_bytes(corruptor(_build_fru_eeprom()))

        with mock.patch(
            'sonic_platform.cable_cartridge.CARTRIDGE_EEPROM_PATH_TEMPLATE',
            str(tmp_path / 'cable_cartridge{}_eeprom'),
        ), mock.patch('sonic_platform.cable_cartridge.logger') as mock_logger:
            cartridge = CableCartridge(0)

        assert cartridge.get_presence() is False
        assert cartridge.get_slot() == NOT_AVAILABLE
        assert cartridge.get_tray() == NOT_AVAILABLE
        assert cartridge.get_serial() == NOT_AVAILABLE
        assert cartridge.get_model() == NOT_AVAILABLE
        assert cartridge.get_manufacture_date() == NOT_AVAILABLE
        mock_logger.log_warning.assert_called_once()

    @pytest.mark.parametrize('kwargs', [
        {'include_custom': False},
        {'custom_bytes': b'\x01\x02'},
        {'serial': ''},
    ])
    def test_incomplete_fru_rejected(self, kwargs):
        with pytest.raises(ValueError):
            parse_ipmi_fru(_build_fru_eeprom(**kwargs))

    def test_device_data_manager_cable_cartridge_count(self):
        from sonic_platform.device_data import DeviceDataManager

        DeviceDataManager.get_cable_cartridge_count.__wrapped__.return_value = None
        try:
            with mock.patch('sonic_platform.device_data.utils.read_int_from_file', return_value=4) as mock_read:
                assert DeviceDataManager.get_cable_cartridge_count() == 4
                mock_read.assert_called_once_with(
                    '/var/run/hw-management/config/cartridge_counter',
                    default=0,
                    log_func=None,
                )
        finally:
            DeviceDataManager.get_cable_cartridge_count.__wrapped__.return_value = None
