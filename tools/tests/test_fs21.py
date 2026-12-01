#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for :mod:`tools.fs21` — the FS-21 frame codec.

The reference frame below is the one documented in ``docs/protocol.md`` and in
the frame-layout SVG; if the codec drifts from the docs, these tests fail.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools import fs21  # noqa: E402


REFERENCE_FRAME = bytes.fromhex(
    "21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E"
)


class TestCrc:
    def test_crc8_empty(self):
        assert fs21.crc8(b"") == 0x00

    def test_crc8_known_vector(self):
        # CRC-8/ATM of the ASCII string "123456789" is 0xF4
        assert fs21.crc8(b"123456789") == 0xF4

    def test_crc16_modbus_known_vector(self):
        # CRC-16/MODBUS of "123456789" is 0x4B37
        assert fs21.crc16_modbus(b"123456789") == 0x4B37

    def test_crc16_matches_firmware_table_order(self):
        # The C implementation returns (hi << 8 | lo); the value must stay the same.
        assert fs21.crc16_modbus(bytes(range(16))) == 0xE7B4


class TestBuild:
    def test_reference_frame(self):
        frame = fs21.build_frame(0x002B, 0x54, b"T26.3H56.20", battery=99)
        assert frame == REFERENCE_FRAME
        assert len(frame) == 21

    def test_frame_length_is_header_plus_payload_plus_crc(self):
        for payload in (b"", b"a", b"T26.3H56.20", b"x" * 200):
            frame = fs21.build_frame(0x402C, 0x66, payload)
            assert len(frame) == fs21.DATA_OFFSET + len(payload) + fs21.FSP_CRC_BYTES

    def test_control_flag_sets_data_type(self):
        frame = fs21.build_frame(0x402F, 0x62, b"\x01", data_type=fs21.DATA_TYPE_CONTROL)
        assert frame[fs21.DATA_TYPE_OFF] == 0x01

    def test_address_is_big_endian(self):
        frame = fs21.build_frame(0x1234, 0x54, b"")
        assert frame[fs21.SENSOR_ID_H_OFF] == 0x12
        assert frame[fs21.SENSOR_ID_L_OFF] == 0x34

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"addr": 0x10000, "sensor_type": 0x54, "payload": b""},
            {"addr": 0x002B, "sensor_type": 0x100, "payload": b""},
            {"addr": 0x002B, "sensor_type": 0x54, "payload": b"", "battery": 101},
            {"addr": 0x002B, "sensor_type": 0x54, "payload": b"x" * 256},
        ],
    )
    def test_out_of_range_arguments_are_rejected(self, kwargs):
        with pytest.raises(fs21.FrameError):
            fs21.build_frame(**kwargs)


class TestParse:
    def test_reference_frame_roundtrip(self):
        info = fs21.parse_frame(REFERENCE_FRAME)
        assert info["head"] == 0x21
        assert info["data_len"] == 11
        assert info["data_offset"] == 9
        assert info["data_type"] == fs21.DATA_TYPE_UPLOAD
        assert chr(info["network"]) == "W"
        assert info["addr"] == 0x002B
        assert info["sensor_type"] == 0x54
        assert info["battery"] == 99
        assert info["payload"] == b"T26.3H56.20"
        assert info["crc"] == 0x8E
        assert info["device"] == "temp-hum"

    def test_all_documented_devices_roundtrip(self):
        for name, (sensor_type, addr) in fs21.DEVICES.items():
            if addr == 0xFFFF:
                continue
            frame = fs21.build_frame(addr, sensor_type, b"\x01\x02")
            info = fs21.parse_frame(frame)
            assert info["addr"] == addr
            assert info["sensor_type"] == sensor_type
            assert info["device"] == name

    def test_empty_frame_rejected(self):
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(b"")
        assert excinfo.value.code == -1

    def test_short_frame_rejected(self):
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(bytes([0x21, 0x00, 0x09]))
        assert excinfo.value.code == -1

    def test_bad_header(self):
        broken = bytearray(REFERENCE_FRAME)
        broken[0] = 0x22
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(bytes(broken))
        assert excinfo.value.code == -2

    def test_bad_network_type(self):
        broken = bytearray(REFERENCE_FRAME)
        broken[fs21.NETWORK_TYPE_OFF] = ord("E")
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(bytes(broken))
        assert excinfo.value.code == -3

    def test_bad_crc(self):
        broken = bytearray(REFERENCE_FRAME)
        broken[-1] ^= 0xFF
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(bytes(broken))
        assert excinfo.value.code == -7

    def test_truncated_payload(self):
        with pytest.raises(fs21.FrameError) as excinfo:
            fs21.parse_frame(REFERENCE_FRAME[:-1])
        assert excinfo.value.code == -1


class TestHexHelpers:
    def test_to_hex_is_uppercase_and_spaced(self):
        assert fs21.to_hex(bytes([0x21, 0xAB, 0x00])) == "21 AB 00"

    def test_from_hex_accepts_several_styles(self):
        assert fs21.from_hex("21 0B 09") == fs21.from_hex("21,0B,09")
        assert fs21.from_hex("0x21 0x0B") == bytes([0x21, 0x0B])

    def test_hex_roundtrip(self):
        assert fs21.from_hex(fs21.to_hex(REFERENCE_FRAME)) == REFERENCE_FRAME


class TestCli:
    def test_encode_output_matches_docs(self, capsys):
        rc = fs21.main(["encode", "--addr", "0x002B", "--type", "0x54", "--battery", "99",
                        "--payload", "T26.3H56.20"])
        assert rc == 0
        assert capsys.readouterr().out.strip() == (
            "21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E"
        )

    def test_decode_output_matches_docs(self, capsys):
        rc = fs21.main(["decode", fs21.to_hex(REFERENCE_FRAME)])
        assert rc == 0
        out = capsys.readouterr().out
        assert "head=0x21 type=upload net=W addr=0x002B sensor=0x54 battery=99%" in out
        assert 'payload(11) = "T26.3H56.20"' in out
        assert "crc=0x8E OK" in out

    def test_decode_reports_error_and_exit_code(self, capsys):
        rc = fs21.main(["decode", "21 0B 09 00 57 00 2B 54 63 00"])
        assert rc == 1
        assert "error:" in capsys.readouterr().err

    def test_selftest_passes(self, capsys):
        assert fs21.main(["selftest"]) == 0
        assert "all checks passed" in capsys.readouterr().out

    def test_type_name_lookup(self):
        rc = fs21.main(["encode", "--type-name", "temp-hum", "--payload", "T26.3H56.20"])
        assert rc == 0
