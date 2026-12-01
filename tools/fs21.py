#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FS-21 packet codec — a pure-stdlib reimplementation of the firmware's
``Src/fs_protocol.c`` + ``Src/fs_crc.c``.

Frame layout (21 bytes when the payload is 11 bytes)::

    +--------+---------+--------+-----------+---------+--------+--------+--------+--------+----------+---------+
    | HEAD   | DATA_LEN| OFFSET | DATA_TYPE | NETWORK | ID_H   | ID_L   | SENSOR | BATT   | PAYLOAD  | CRC-8   |
    | 0x21   |   N     |   9    | 00/01     |  'W'    | addr>>8| addr&FF| type   | 0..100 |  N bytes | 1 byte  |
    +--------+---------+--------+-----------+---------+--------+--------+--------+--------+----------+---------+

    CRC-8 (poly 0x07, init 0x00, no reflection, xorout 0x00) covers the
    first 9 + N bytes and is appended as the last byte.

CLI examples::

    $ python tools/fs21.py encode --addr 0x002B --type 0x54 --battery 99 --payload "T26.3H56.20"
    21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E

    $ python tools/fs21.py decode "21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E"
    head=0x21 type=upload net=W addr=0x002B sensor=0x54 battery=99%
    payload(11) = "T26.3H56.20"
    crc=0x8E OK

No third-party dependency is used, so this file also runs on the bare
Python that ships with STM32CubeMX toolchains.
"""

from __future__ import annotations

import argparse
import sys
from typing import Dict, Optional, Tuple

# --------------------------------------------------------------------------
# Frame constants — keep in sync with firmware/*/Inc/fs_protocol.h
# --------------------------------------------------------------------------

PROTOCOL_HEAD = 0x21
DATA_OFFSET = 9
FSP_CRC_BYTES = 1
NETWORK_WIFI = 0x57  # 'W'

DATA_TYPE_UPLOAD = 0x00
DATA_TYPE_CONTROL = 0x01

HEAD_OFF = 0
DATA_LEN_OFF = 1
DATA_OFFSET_OFF = 2
DATA_TYPE_OFF = 3
NETWORK_TYPE_OFF = 4
SENSOR_ID_H_OFF = 5
SENSOR_ID_L_OFF = 6
SENSOR_TYPE_OFF = 7
BATTERY_PERCENT_OFF = 8
VALID_DATA_OFF = 9

#: ``name`` -> (sensor type byte, default sensor address)
DEVICES: Dict[str, Tuple[int, int]] = {
    "fan": (0x66, 0x402C),
    "light": (0x4C, 0x002A),
    "temp-hum": (0x54, 0x002B),
    "gas": (0x47, 0x002D),
    "photoactor": (0x50, 0x002F),
    "flame": (0x26, 0x002E),
    "lamp": (0x6C, 0x402D),
    "relay": (0x72, 0x402E),
    "beep": (0x62, 0x402F),
    "infrared": (0x49, 0x0032),
    "ultrasonic": (0x55, 0x0033),
    "touch": (0x34, 0x0034),
    "err": (0xFF, 0xFFFF),
}

TYPE_TO_NAME = {value[0]: name for name, value in DEVICES.items()}
ADDR_TO_NAME = {value[1]: name for name, value in DEVICES.items()}

#: ``analysis_Packet()`` error codes, mirrored for the Python side.
ERROR_CODES = {
    -1: "null pointer",
    -2: "bad header (expected 0x21)",
    -3: "bad network type (expected 'W')",
    -4: "device address high byte mismatch",
    -5: "device address low byte mismatch",
    -6: "device type mismatch",
    -7: "CRC-8 mismatch",
}


class FrameError(ValueError):
    """Raised when a frame cannot be built or parsed."""

    def __init__(self, code: int, message: Optional[str] = None) -> None:
        self.code = code
        super().__init__(message or ERROR_CODES.get(code, "unknown error"))


# --------------------------------------------------------------------------
# Checksums
# --------------------------------------------------------------------------


def crc8(data: bytes) -> int:
    """CRC-8/ATM: poly 0x07, init 0x00, refin/refout false, xorout 0x00."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def crc16_modbus(data: bytes) -> int:
    """CRC-16/MODBUS — same result as ``usMBCRC16()`` in ``Src/fs_crc.c``."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


# --------------------------------------------------------------------------
# Encode / decode
# --------------------------------------------------------------------------


def build_frame(
    addr: int,
    sensor_type: int,
    payload: bytes,
    battery: int = 100,
    data_type: int = DATA_TYPE_UPLOAD,
    network: int = NETWORK_WIFI,
) -> bytes:
    """Assemble a complete FS-21 frame (header + payload + CRC-8)."""
    if not 0 <= addr <= 0xFFFF:
        raise FrameError(-1, "address out of range (0..0xFFFF)")
    if not 0 <= sensor_type <= 0xFF:
        raise FrameError(-1, "sensor type out of range (0..0xFF)")
    if not 0 <= battery <= 100:
        raise FrameError(-1, "battery percent out of range (0..100)")
    if len(payload) > 0xFF:
        raise FrameError(-1, "payload too long (max 255 bytes)")

    frame = bytearray(
        [
            PROTOCOL_HEAD,
            len(payload),
            DATA_OFFSET,
            data_type,
            network,
            (addr >> 8) & 0xFF,
            addr & 0xFF,
            sensor_type,
            battery,
        ]
    )
    frame.extend(payload)
    frame.append(crc8(bytes(frame)))
    return bytes(frame)


def parse_frame(data: bytes) -> Dict[str, object]:
    """Parse and validate a frame; raises :class:`FrameError` on any mismatch."""
    if not data:
        raise FrameError(-1)
    if len(data) < DATA_OFFSET + FSP_CRC_BYTES:
        raise FrameError(-1, "frame shorter than the 10-byte minimum")
    if data[HEAD_OFF] != PROTOCOL_HEAD:
        raise FrameError(-2)
    if data[NETWORK_TYPE_OFF] != NETWORK_WIFI:
        raise FrameError(-3)

    data_len = data[DATA_LEN_OFF]
    expected = DATA_OFFSET + data_len + FSP_CRC_BYTES
    if len(data) != expected:
        raise FrameError(-1, "length mismatch: header says %d, got %d" % (expected, len(data)))

    got_crc = data[-1]
    want_crc = crc8(data[:-1])
    if got_crc != want_crc:
        raise FrameError(-7, "CRC-8 mismatch: got 0x%02X, expected 0x%02X" % (got_crc, want_crc))

    addr = (data[SENSOR_ID_H_OFF] << 8) | data[SENSOR_ID_L_OFF]
    sensor_type = data[SENSOR_TYPE_OFF]
    return {
        "head": data[HEAD_OFF],
        "data_len": data_len,
        "data_offset": data[DATA_OFFSET_OFF],
        "data_type": data[DATA_TYPE_OFF],
        "network": data[NETWORK_TYPE_OFF],
        "addr": addr,
        "sensor_type": sensor_type,
        "battery": data[BATTERY_PERCENT_OFF],
        "payload": bytes(data[VALID_DATA_OFF : VALID_DATA_OFF + data_len]),
        "crc": got_crc,
        "device": ADDR_TO_NAME.get(addr) or TYPE_TO_NAME.get(sensor_type) or "unknown",
    }


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def to_hex(data: bytes) -> str:
    return " ".join("%02X" % byte for byte in data)


def from_hex(text: str) -> bytes:
    cleaned = text.replace(",", " ").replace("0x", " ").replace("0X", " ")
    tokens = cleaned.split()
    try:
        return bytes(int(token, 16) for token in tokens)
    except ValueError as exc:
        raise SystemExit("invalid hex input: %s" % exc)


def _type_from_args(args: argparse.Namespace) -> int:
    if args.type_name:
        key = args.type_name.lower()
        if key not in DEVICES:
            raise SystemExit("unknown device %r; known: %s" % (key, ", ".join(sorted(DEVICES))))
        return DEVICES[key][0]
    return int(str(args.type), 0)


def _addr_from_args(args: argparse.Namespace) -> int:
    if args.addr is not None:
        return int(str(args.addr), 0)
    if args.type_name:
        return DEVICES[args.type_name.lower()][1]
    raise SystemExit("either --addr or --type-name is required")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def cmd_encode(args: argparse.Namespace) -> int:
    payload = args.payload.encode(args.encoding)
    frame = build_frame(
        addr=_addr_from_args(args),
        sensor_type=_type_from_args(args),
        payload=payload,
        battery=args.battery,
        data_type=DATA_TYPE_CONTROL if args.control else DATA_TYPE_UPLOAD,
    )
    print(to_hex(frame))
    if args.verbose:
        print("length=%d crc=0x%02X" % (len(frame), frame[-1]))
    return 0


def cmd_decode(args: argparse.Namespace) -> int:
    data = from_hex(" ".join(args.hex))
    try:
        info = parse_frame(data)
    except FrameError as exc:
        print("error: %s (code %d)" % (exc, exc.code), file=sys.stderr)
        return 1

    kind = "control" if info["data_type"] == DATA_TYPE_CONTROL else "upload"
    print(
        "head=0x%02X type=%s net=%s addr=0x%04X sensor=0x%02X battery=%d%%"
        % (
            info["head"],
            kind,
            chr(info["network"]),
            info["addr"],
            info["sensor_type"],
            info["battery"],
        )
    )
    payload = info["payload"]
    try:
        text = payload.decode("utf-8")
        shown = '"%s"' % text
    except UnicodeDecodeError:
        shown = to_hex(payload)
    print("payload(%d) = %s" % (len(payload), shown))
    print("crc=0x%02X OK" % info["crc"])
    if args.verbose:
        print("device guess: %s" % info["device"])
    return 0


def cmd_selftest(_: argparse.Namespace) -> int:
    cases = [
        (0x002B, 0x54, b"T26.3H56.20"),
        (0x402C, 0x66, b"\x01"),
        (0x002A, 0x4C, b"light,862"),
        (0x402F, 0x62, b"\x00"),
    ]
    failures = 0
    for addr, sensor_type, payload in cases:
        frame = build_frame(addr, sensor_type, payload)
        try:
            info = parse_frame(frame)
        except FrameError as exc:
            failures += 1
            print("FAIL %04X: %s" % (addr, exc))
            continue
        ok = info["addr"] == addr and info["sensor_type"] == sensor_type and info["payload"] == payload
        print("%s %04X %-14s %s" % ("PASS" if ok else "FAIL", addr, sensor_type, to_hex(frame)))
        failures += 0 if ok else 1

    # corrupted CRC must be rejected
    broken = bytearray(build_frame(0x002B, 0x54, b"T26.3H56.20"))
    broken[-1] ^= 0xFF
    try:
        parse_frame(bytes(broken))
        print("FAIL corrupted CRC was accepted")
        failures += 1
    except FrameError as exc:
        print("PASS corrupted CRC rejected (code %d)" % exc.code)

    print("\n%s" % ("all checks passed" if failures == 0 else "%d check(s) failed" % failures))
    return 0 if failures == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fs21.py",
        description="FS-21 packet codec (pure Python, no dependencies)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    enc = sub.add_parser("encode", help="build a frame from a payload")
    enc.add_argument("--addr", help="sensor address, e.g. 0x002B")
    enc.add_argument("--type", default="0x54", help="sensor type byte, e.g. 0x54")
    enc.add_argument("--type-name", help="device name (fan/light/temp-hum/...), overrides --type and --addr")
    enc.add_argument("--battery", type=int, default=100, help="battery percent 0..100")
    enc.add_argument("--payload", default="", help="payload string")
    enc.add_argument("--encoding", default="utf-8", help="payload encoding (default utf-8)")
    enc.add_argument("--control", action="store_true", help="mark as a control frame (data type 0x01)")
    enc.add_argument("-v", "--verbose", action="store_true")
    enc.set_defaults(func=cmd_encode)

    dec = sub.add_parser("decode", help="parse a frame from a hex string")
    dec.add_argument("hex", nargs="+", help='hex bytes, e.g. "21 0B 09 ..."')
    dec.add_argument("-v", "--verbose", action="store_true")
    dec.set_defaults(func=cmd_decode)

    self_test = sub.add_parser("selftest", help="run built-in round-trip checks")
    self_test.set_defaults(func=cmd_selftest)

    return parser


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
