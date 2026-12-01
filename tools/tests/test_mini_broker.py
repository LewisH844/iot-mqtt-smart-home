# -*- coding: utf-8 -*-
"""Unit tests for the development broker's wire helpers.

The broker itself is exercised by hand against the dashboard; what is easy to get
wrong (and silent when wrong) is the length varint and topic-filter matching, so
those get real tests.
"""

import io

import pytest

from tools import mini_broker


# --------------------------------------------------------------- length varint
@pytest.mark.parametrize(
    "value,expected",
    [
        (0, b"\x00"),
        (1, b"\x01"),
        (127, b"\x7f"),
        (128, b"\x80\x01"),
        (16383, b"\xff\x7f"),
        (16384, b"\x80\x80\x01"),
        (2097151, b"\xff\xff\x7f"),
        (268435455, b"\xff\xff\xff\x7f"),  # protocol maximum
    ],
)
def test_encode_length_matches_mqtt_spec(value, expected):
    assert mini_broker.encode_length(value) == expected


@pytest.mark.parametrize("value", [0, 1, 127, 128, 300, 16383, 16384, 2097151, 268435455])
def test_decode_length_roundtrip(value):
    encoded = mini_broker.encode_length(value)
    stream = io.BytesIO(encoded)

    def read_byte():
        data = stream.read(1)
        return data[0] if data else None

    decoded, consumed = mini_broker.decode_length(read_byte)
    assert decoded == value
    assert consumed == len(encoded)


def test_decode_length_rejects_malformed_stream():
    # five continuation bytes exceed the 4-byte maximum
    stream = io.BytesIO(b"\x80\x80\x80\x80\x80\x01")

    def read_byte():
        data = stream.read(1)
        return data[0] if data else None

    with pytest.raises(ValueError):
        mini_broker.decode_length(read_byte)


# --------------------------------------------------------------- topic filters
@pytest.mark.parametrize(
    "topic_filter,topic,matches",
    [
        ("topic", "topic", True),
        ("topic", "topic/extra", False),
        ("#", "anything", True),
        ("#", "a/b/c", True),
        ("sensors/+", "sensors/temp", True),
        ("sensors/+", "sensors/temp/hum", False),
        ("sensors/#", "sensors", True),
        ("sensors/#", "sensors/temp/hum", True),
        ("+/temp/hum", "node1/temp/hum", True),
        ("+/temp/hum", "node1/temp", False),
        ("TopicRecv", "topicrecv", False),  # MQTT topics are case sensitive
    ],
)
def test_topic_matches(topic_filter, topic, matches):
    assert mini_broker.topic_matches(topic_filter, topic) is matches


# --------------------------------------------------------------- wire encoding
def test_encode_string_is_length_prefixed_utf8():
    assert mini_broker.encode_string("topic") == b"\x00\x05topic"
    # Chinese topic: 2 bytes per character, counted in bytes not characters
    assert mini_broker.encode_string("温度") == b"\x00\x06\xe6\xb8\xa9\xe5\xba\xa6"


def test_packet_type_constants():
    assert mini_broker.CONNECT == 0x10
    assert mini_broker.CONNACK == 0x20
    assert mini_broker.PUBLISH == 0x30
    assert mini_broker.PUBACK == 0x40
    assert mini_broker.SUBSCRIBE == 0x80  # type nibble, compared after masking
    assert mini_broker.SUBACK == 0x90
    assert mini_broker.PINGREQ == 0xC0
    assert mini_broker.PINGRESP == 0xD0
    assert mini_broker.DISCONNECT == 0xE0


def test_protocol_names_cover_mqtt_versions():
    assert mini_broker.PROTOCOL_NAMES[4] == "MQTT3.1.1"
    assert mini_broker.PROTOCOL_NAMES[5] == "MQTT5.0"
