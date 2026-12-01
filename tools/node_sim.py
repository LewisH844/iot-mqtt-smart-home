#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MQTT node simulator — stands in for the STM32 boards when you have no hardware.

It speaks MQTT 3.1.1 over a plain TCP socket using **only the standard library**
(no paho-mqtt), so it runs anywhere Python runs, including a fresh Windows box
with nothing installed.

It mirrors what the firmware does:

* ``--mode temp``   publishes ``temp,26.30,hum,56.20`` to ``topic`` every 1.5 s
* ``--mode light``  publishes ``light,862`` to ``topic`` every 1.5 s
* ``--mode all``    both of the above
* ``--mode listen`` subscribes ``TopicRecv`` and only prints the commands

Incoming commands are printed and answered the same way the real board would
(LED/FAN/BEEP/LOCK are just log lines here).

Examples::

    # 1. start a broker, e.g.  docker run -d -p 1883:1883 emqx/emqx
    # 2. pretend to be the temperature node
    python tools/node_sim.py --host 127.0.0.1 --mode temp

    # 3. drive the fan from the command line
    python tools/node_sim.py --mode listen
    python tools/node_sim.py --mode control --command FANON
"""

from __future__ import annotations

import argparse
import os
import random
import socket
import sys
import time
from typing import Iterator, List, Optional, Tuple

DEFAULT_TOPIC_UPLINK = "topic"
DEFAULT_TOPIC_DOWNLINK = "TopicRecv"

# MQTT control packet types
CONNECT = 0x10
CONNACK = 0x20
PUBLISH = 0x30
PUBACK = 0x40
SUBSCRIBE = 0x82
SUBACK = 0x90
PINGREQ = 0xC0
PINGRESP = 0xD0
DISCONNECT = 0xE0


# --------------------------------------------------------------------------
# Wire helpers
# --------------------------------------------------------------------------


def encode_length(length: int) -> bytes:
    """MQTT "remaining length" varint."""
    out = bytearray()
    while True:
        digit = length % 128
        length //= 128
        if length > 0:
            digit |= 0x80
        out.append(digit)
        if length == 0:
            return bytes(out)


def encode_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return len(raw).to_bytes(2, "big") + raw


def recv_exact(sock: socket.socket, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = sock.recv(count - len(chunks))
        if not chunk:
            raise ConnectionError("connection closed by broker")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_packet(sock: socket.socket) -> Tuple[int, bytes]:
    header = recv_exact(sock, 1)[0]
    multiplier = 1
    length = 0
    while True:
        digit = recv_exact(sock, 1)[0]
        length += (digit & 0x7F) * multiplier
        if not digit & 0x80:
            break
        multiplier *= 128
        if multiplier > 128 ** 3:
            raise ValueError("malformed remaining length")
    body = recv_exact(sock, length) if length else b""
    return header, body


# --------------------------------------------------------------------------
# Minimal MQTT 3.1.1 client
# --------------------------------------------------------------------------


class MqttClient:
    def __init__(
        self,
        host: str,
        port: int = 1883,
        client_id: str = "node-sim",
        username: Optional[str] = None,
        password: Optional[str] = None,
        keepalive: int = 60,
    ) -> None:
        self.host = host
        self.port = port
        self.client_id = client_id
        self.username = username
        self.password = password
        self.keepalive = keepalive
        self.sock: Optional[socket.socket] = None
        self._packet_id = 0
        self._last_ping = 0.0

    # -- lifecycle ------------------------------------------------------
    def connect(self, timeout: float = 5.0) -> None:
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        self.sock.settimeout(0.5)

        flags = 0x02  # clean session
        payload = encode_string(self.client_id)
        if self.username is not None:
            flags |= 0x80
            payload += encode_string(self.username)
        if self.password is not None:
            flags |= 0x40
            payload += encode_string(self.password)

        variable = encode_string("MQTT") + bytes([0x04, flags]) + self.keepalive.to_bytes(2, "big")
        body = variable + payload
        self.sock.sendall(bytes([CONNECT]) + encode_length(len(body)) + body)

        header, body = recv_packet(self.sock)
        if header >> 4 != CONNACK >> 4:
            raise ConnectionError("expected CONNACK, got 0x%02X" % header)
        if len(body) >= 2 and body[1] != 0:
            raise ConnectionError("broker rejected connection: return code %d" % body[1])
        self._last_ping = time.time()

    def disconnect(self) -> None:
        if self.sock is None:
            return
        try:
            self.sock.sendall(bytes([DISCONNECT, 0x00]))
        except OSError:
            pass
        finally:
            self.sock.close()
            self.sock = None

    def __enter__(self) -> "MqttClient":
        self.connect()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.disconnect()

    # -- operations -----------------------------------------------------
    def _next_packet_id(self) -> int:
        self._packet_id = (self._packet_id % 0xFFFF) + 1
        return self._packet_id

    def subscribe(self, topic: str, qos: int = 1) -> None:
        assert self.sock is not None
        packet_id = self._next_packet_id()
        body = packet_id.to_bytes(2, "big") + encode_string(topic) + bytes([qos])
        self.sock.sendall(bytes([SUBSCRIBE]) + encode_length(len(body)) + body)

    def publish(self, topic: str, payload: bytes, qos: int = 0, retain: bool = False) -> None:
        assert self.sock is not None
        body = encode_string(topic)
        if qos > 0:
            body += self._next_packet_id().to_bytes(2, "big")
        body += payload
        header = PUBLISH | (qos << 1) | (0x01 if retain else 0x00)
        self.sock.sendall(bytes([header]) + encode_length(len(body)) + body)

    def poll(self, timeout: float = 0.5) -> Iterator[Tuple[str, bytes]]:
        """Yield ``(topic, payload)`` for every inbound PUBLISH within *timeout*."""
        assert self.sock is not None
        deadline = time.time() + timeout
        self.sock.settimeout(0.2)

        while time.time() < deadline:
            try:
                header, body = recv_packet(self.sock)
            except socket.timeout:
                self._maybe_ping()
                continue
            except ConnectionError:
                raise

            kind = header >> 4
            if kind == 3:  # PUBLISH
                qos = (header >> 1) & 0x03
                topic_len = int.from_bytes(body[0:2], "big")
                topic = body[2 : 2 + topic_len].decode("utf-8", "replace")
                rest = body[2 + topic_len :]
                if qos > 0:
                    packet_id = rest[:2]
                    rest = rest[2:]
                    self.sock.sendall(bytes([PUBACK]) + encode_length(2) + packet_id)
                yield topic, rest
            # CONNACK/SUBACK/PINGRESP need no handling

        self._maybe_ping()

    def _maybe_ping(self) -> None:
        assert self.sock is not None
        if self.keepalive and time.time() - self._last_ping > self.keepalive / 2:
            try:
                self.sock.sendall(bytes([PINGREQ, 0x00]))
            except OSError:
                pass
            self._last_ping = time.time()


# --------------------------------------------------------------------------
# Simulator
# --------------------------------------------------------------------------

ACTUATORS = ("LED1", "LED2", "LED3", "FAN", "BEEP", "LOCK")


def describe_command(command: str) -> str:
    upper = command.strip().upper()
    for name in ACTUATORS:
        if upper.startswith(name):
            state = "ON" if upper.endswith("ON") else "OFF"
            return "%-5s -> %s" % (name, state)
    return "unknown command: %r" % command


def make_payload(mode: str) -> str:
    """Mimic the firmware's ``sprintf`` output."""
    if mode == "light":
        return "light,%d" % random.randint(400, 1200)
    temperature = round(random.uniform(22.0, 28.0), 2)
    humidity = round(random.uniform(45.0, 70.0), 2)
    return "temp,%.2f,hum,%.2f" % (temperature, humidity)


def run_simulator(args: argparse.Namespace) -> int:
    client_id = args.client_id or "node-sim-%d" % os.getpid()
    print("[sim] connecting to %s:%d as %s" % (args.host, args.port, client_id))
    client = MqttClient(
        args.host,
        args.port,
        client_id=client_id,
        username=args.username,
        password=args.password,
    )
    client.connect()
    print("[sim] connected")

    try:
        if args.mode == "control":
            payload = args.command.upper().encode()
            client.publish(args.downlink_topic, payload, qos=1)
            print("[sim] published %r -> %s" % (payload.decode(), args.downlink_topic))
            time.sleep(0.3)
            return 0

        client.subscribe(args.downlink_topic, qos=1)
        print("[sim] subscribed %s" % args.downlink_topic)

        next_publish = 0.0
        while True:
            if args.mode in ("temp", "light", "all") and time.time() >= next_publish:
                payload = make_payload("temp" if args.mode == "all" else args.mode)
                client.publish(args.uplink_topic, payload.encode(), qos=1)
                print("[sim] publish %s -> %s" % (payload, args.uplink_topic))
                next_publish = time.time() + args.interval

                if args.mode == "all":
                    light = make_payload("light")
                    client.publish(args.uplink_topic, light.encode(), qos=1)
                    print("[sim] publish %s -> %s" % (light, args.uplink_topic))

            for topic, payload in client.poll(timeout=0.3):
                text = payload.decode("utf-8", "replace")
                print("[sim] recv %s <- %s  (%s)" % (text, topic, describe_command(text)))
    except KeyboardInterrupt:
        print("\n[sim] interrupted")
    finally:
        client.disconnect()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="node_sim.py",
        description="MQTT node simulator (stdlib only, no paho-mqtt required)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--host", default="127.0.0.1", help="broker host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=1883, help="broker port (default 1883)")
    parser.add_argument("--username", default=None, help="MQTT username")
    parser.add_argument("--password", default=None, help="MQTT password")
    parser.add_argument("--client-id", default=None, help="MQTT client id")
    parser.add_argument("--uplink-topic", default=DEFAULT_TOPIC_UPLINK, help="telemetry topic")
    parser.add_argument("--downlink-topic", default=DEFAULT_TOPIC_DOWNLINK, help="command topic")
    parser.add_argument(
        "--mode",
        default="temp",
        choices=["temp", "light", "all", "listen", "control"],
        help="what to simulate (default temp)",
    )
    parser.add_argument("--interval", type=float, default=1.5, help="publish period in seconds")
    parser.add_argument("--command", default="LED1ON", help="command to send in --mode control")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run_simulator(args)
    except (ConnectionError, OSError) as exc:
        print("[sim] error: %s" % exc, file=sys.stderr)
        print("[sim] is a broker running on %s:%d ?" % (args.host, args.port), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
