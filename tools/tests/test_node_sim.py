#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for :mod:`tools.node_sim` — wire helpers and payload generator.

Only the pure functions are tested here; the MQTT client itself needs a broker,
which CI does not have. ``docs/protocol.md`` documents the payload grammar these
tests pin down.
"""

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools import node_sim  # noqa: E402


class TestWireHelpers:
    @pytest.mark.parametrize(
        "length,expected",
        [
            (0, "00"),
            (127, "7F"),
            (128, "8001"),
            (16_383, "FF7F"),
            (16_384, "808001"),
            (2_097_151, "FFFF7F"),
        ],
    )
    def test_encode_length(self, length, expected):
        assert node_sim.encode_length(length).hex().upper() == expected

    def test_encode_length_roundtrip_against_decoder(self):
        # decode with the same algorithm the server side would use
        for length in (0, 1, 127, 128, 300, 65_535):
            encoded = node_sim.encode_length(length)
            decoded = 0
            multiplier = 1
            for digit in encoded:
                decoded += (digit & 0x7F) * multiplier
                multiplier *= 128
            assert decoded == length

    def test_encode_string_is_length_prefixed_utf8(self):
        assert node_sim.encode_string("MQTT") == b"\x00\x04MQTT"
        assert node_sim.encode_string("灯") == b"\x00\x03" + "灯".encode("utf-8")

    def test_default_topics_match_firmware(self):
        assert node_sim.DEFAULT_TOPIC_UPLINK == "topic"
        assert node_sim.DEFAULT_TOPIC_DOWNLINK == "TopicRecv"

    def test_packet_type_constants(self):
        assert node_sim.CONNECT == 0x10
        assert node_sim.SUBSCRIBE == 0x82
        assert node_sim.PUBLISH == 0x30
        assert node_sim.DISCONNECT == 0xE0


class TestCommands:
    @pytest.mark.parametrize(
        "command,actor,state",
        [
            ("LED1ON", "LED1", "ON"),
            ("LED1OFF", "LED1", "OFF"),
            ("LED2ON", "LED2", "ON"),
            ("LED3OFF", "LED3", "OFF"),
            ("FANON", "FAN", "ON"),
            ("FANOFF", "FAN", "OFF"),
            ("BEEPON", "BEEP", "ON"),
            ("BEEPOFF", "BEEP", "OFF"),
            ("LOCKON", "LOCK", "ON"),
            ("LOCKOFF", "LOCK", "OFF"),
        ],
    )
    def test_describe_command(self, command, actor, state):
        described = node_sim.describe_command(command)
        assert actor in described
        assert state in described

    def test_describe_command_is_case_insensitive(self):
        assert "FAN" in node_sim.describe_command("fanon")

    def test_describe_command_unknown(self):
        described = node_sim.describe_command("SOMETHINGELSE")
        assert described.startswith("unknown command")

    def test_all_commands_are_uppercase_and_unique(self):
        commands = [
            "LED1ON", "LED1OFF", "LED2ON", "LED2OFF", "LED3ON", "LED3OFF",
            "FANON", "FANOFF", "BEEPON", "BEEPOFF", "LOCKON", "LOCKOFF",
        ]
        assert len(set(commands)) == len(commands)
        assert all(command == command.upper() for command in commands)


class TestPayloads:
    def test_temp_payload_format(self):
        payload = node_sim.make_payload("temp")
        assert re.fullmatch(r"temp,\d+\.\d{2},hum,\d+\.\d{2}", payload), payload

    def test_light_payload_format(self):
        payload = node_sim.make_payload("light")
        assert re.fullmatch(r"light,\d+", payload), payload

    def test_temp_payload_parses_with_dashboard_rules(self):
        # mirrors MainWindow::updateMessage(): split on ',' then index by position
        fields = node_sim.make_payload("temp").split(",")
        assert fields[0] == "temp"
        assert 0.0 <= float(fields[1]) <= 60.0
        assert fields[2] == "hum"
        assert 0.0 <= float(fields[3]) <= 100.0

    def test_light_payload_parses_with_dashboard_rules(self):
        fields = node_sim.make_payload("light").split(",")
        assert fields[0] == "light"
        assert 0 <= int(fields[1]) <= 3300

    def test_payloads_are_within_mqtt_limits(self):
        for mode in ("temp", "light"):
            assert len(node_sim.make_payload(mode)) < 64
