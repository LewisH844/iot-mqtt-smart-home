#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A tiny MQTT 3.1.1 broker for local development.

Why this exists: the reference deployment uses **EMQX**, but you do not always want
to boot a 150 MB Erlang release just to check that the dashboard receives a curve.
This file implements the subset of MQTT that this project actually uses:

===========================  =========================================
CONNECT / CONNACK            any client id, clean session only
SUBSCRIBE / SUBACK           topic filters with ``+`` and ``#`` wildcards
PUBLISH (QoS 0 / 1)          forwarded to matching subscribers, PUBACK for QoS 1
PINGREQ / PINGRESP           keep-alive
DISCONNECT                   graceful close
===========================  =========================================

**Not implemented** (on purpose — use EMQX for anything serious): QoS 2, retained
messages, will messages, sessions/resume, authentication, TLS, $SYS topics,
persistence, clustering.

Run it::

    python tools/mini_broker.py                    # 0.0.0.0:1883, logs every packet
    python tools/mini_broker.py --port 1884 --quiet

Then point the dashboard at ``127.0.0.1:1883`` and feed it::

    python tools/node_sim.py --mode temp --interval 1.0
"""

from __future__ import annotations

import argparse
import socket
import socketserver
import sys
import threading
import time
from typing import Dict, List, Tuple

# ---------------------------------------------------------------- packet types
CONNECT = 0x10
CONNACK = 0x20
PUBLISH = 0x30
PUBACK = 0x40
SUBSCRIBE = 0x80  # received type nibble; the 0x02 flag bits are mandatory but irrelevant here
SUBACK = 0x90
PINGREQ = 0xC0
PINGRESP = 0xD0
DISCONNECT = 0xE0

PROTOCOL_NAMES = {3: "MQTT3.1", 4: "MQTT3.1.1", 5: "MQTT5.0"}


def decode_length(read_byte) -> Tuple[int, int]:
    """MQTT remaining-length varint: returns (value, bytes consumed)."""
    value = 0
    shift = 0
    consumed = 0
    while True:
        byte = read_byte()
        if byte is None:
            raise ConnectionError("socket closed while reading length")
        consumed += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, consumed
        shift += 7
        if shift > 21:
            raise ValueError("malformed remaining length")


def encode_length(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value % 0x80
        value //= 0x80
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def topic_matches(topic_filter: str, topic: str) -> bool:
    """MQTT topic filter matching, including ``+`` and ``#``."""
    if topic_filter == topic or topic_filter == "#":
        return True
    filter_parts = topic_filter.split("/")
    topic_parts = topic.split("/")
    for index, part in enumerate(filter_parts):
        if part == "#":
            return True
        if index >= len(topic_parts):
            return False
        if part != "+" and part != topic_parts[index]:
            return False
    return len(filter_parts) == len(topic_parts)


class ClientState:
    def __init__(self, sock: socket.socket, addr) -> None:
        self.sock = sock
        self.addr = addr
        self.client_id = ""
        self.subscriptions: List[str] = []


class BrokerState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.clients: List[ClientState] = []
        self.verbose = True
        self.stats = {"connect": 0, "subscribe": 0, "publish": 0, "delivered": 0}
        self.started = time.time()

    # ------------------------------------------------------------- plumbing
    def log(self, message: str) -> None:
        if self.verbose:
            stamp = time.strftime("%H:%M:%S")
            print("[%s] %s" % (stamp, message), flush=True)

    def add(self, client: ClientState) -> None:
        with self.lock:
            self.clients.append(client)
            self.stats["connect"] += 1

    def remove(self, client: ClientState) -> None:
        with self.lock:
            if client in self.clients:
                self.clients.remove(client)

    def route(self, topic: str, payload: bytes, origin: ClientState) -> int:
        """Deliver a PUBLISH to every subscriber whose filter matches."""
        with self.lock:
            targets = [
                (client, [f for f in client.subscriptions if topic_matches(f, topic)])
                for client in self.clients
            ]
        delivered = 0
        for client, filters in targets:
            if not filters:
                continue
            body = bytearray()
            body += encode_string(topic)
            body += payload
            packet = bytes([PUBLISH]) + encode_length(len(body)) + bytes(body)
            try:
                client.sock.sendall(packet)
                delivered += 1
            except OSError:
                pass
        with self.lock:
            self.stats["delivered"] += delivered
        return delivered


def encode_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return len(raw).to_bytes(2, "big") + raw


def read_exactly(sock: socket.socket, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = sock.recv(count - len(chunks))
        if not chunk:
            raise ConnectionError("socket closed")
        chunks += chunk
    return bytes(chunks)


class MqttHandler(socketserver.BaseRequestHandler):
    state: BrokerState  # injected via subclass

    def handle(self) -> None:  # noqa: C901 - a protocol loop is naturally branchy
        sock: socket.socket = self.request
        client = ClientState(sock, self.client_address)
        self.state.add(client)
        try:
            while True:
                header = sock.recv(1)
                if not header:
                    break
                packet_type = header[0] & 0xF0
                flags = header[0] & 0x0F

                length, _ = decode_length(lambda: sock.recv(1)[0] if True else None)
                body = read_exactly(sock, length) if length else b""

                if packet_type == CONNECT:
                    self.on_connect(client, body)
                elif packet_type == SUBSCRIBE:
                    self.on_subscribe(client, body)
                elif packet_type == PUBLISH:
                    self.on_publish(client, flags, body)
                elif packet_type == PINGREQ:
                    sock.sendall(bytes([PINGRESP, 0x00]))
                elif packet_type == DISCONNECT:
                    break
                else:
                    self.state.log(
                        "unsupported packet type 0x%02X from %s" % (packet_type, client.client_id or "?")
                    )
        except (ConnectionError, OSError):
            pass
        finally:
            self.state.remove(client)
            try:
                sock.close()
            except OSError:
                pass
            self.state.log("disconnect %s %s" % (client.client_id or "?", self.client_address))

    # ------------------------------------------------------------- handlers
    def on_connect(self, client: ClientState, body: bytes) -> None:
        if len(body) < 12:
            raise ConnectionError("short CONNECT")
        protocol_length = int.from_bytes(body[0:2], "big")
        offset = 2 + protocol_length
        level = body[offset]
        offset += 1
        connect_flags = body[offset]
        offset += 1
        keep_alive = int.from_bytes(body[offset:offset + 2], "big")
        offset += 2

        client_id_size = int.from_bytes(body[offset:offset + 2], "big")
        offset += 2
        client.client_id = body[offset:offset + client_id_size].decode("utf-8", "replace")
        offset += client_id_size

        username = ""
        if connect_flags & 0x80:
            size = int.from_bytes(body[offset:offset + 2], "big")
            offset += 2
            username = body[offset:offset + size].decode("utf-8", "replace")

        client.sock.sendall(bytes([CONNACK, 0x02, 0x00, 0x00]))
        self.state.log(
            "connect  id=%s user=%s %s keepalive=%ds from %s"
            % (
                client.client_id or "?",
                username or "-",
                PROTOCOL_NAMES.get(level, "proto-level-%d" % level),
                keep_alive,
                client.addr[0],
            )
        )

    def on_subscribe(self, client: ClientState, body: bytes) -> None:
        packet_id = body[0:2]
        offset = 2
        granted = bytearray()
        filters: List[str] = []
        while offset < len(body):
            size = int.from_bytes(body[offset:offset + 2], "big")
            offset += 2
            topic_filter = body[offset:offset + size].decode("utf-8", "replace")
            offset += size
            qos = body[offset] if offset < len(body) else 0
            offset += 1
            filters.append(topic_filter)
            granted.append(min(qos, 1))
            client.subscriptions.append(topic_filter)

        payload = bytes([SUBACK]) + encode_length(2 + len(granted)) + packet_id + bytes(granted)
        client.sock.sendall(payload)
        with self.state.lock:
            self.state.stats["subscribe"] += 1
        self.state.log("subscribe id=%s %s" % (client.client_id, " ".join(filters)))

    def on_publish(self, client: ClientState, flags: int, body: bytes) -> None:
        qos = (flags & 0x06) >> 1
        topic_size = int.from_bytes(body[0:2], "big")
        topic = body[2:2 + topic_size].decode("utf-8", "replace")
        offset = 2 + topic_size
        packet_id = b""
        if qos > 0:
            packet_id = body[offset:offset + 2]
            offset += 2
        payload = body[offset:]

        with self.state.lock:
            self.state.stats["publish"] += 1
        delivered = self.state.route(topic, payload, client)
        self.state.log(
            "publish  %-12s qos=%d %3dB -> %d subscriber(s)  %s"
            % (topic, qos, len(payload), delivered, payload[:40].decode("utf-8", "replace"))
        )
        if qos == 1:
            client.sock.sendall(bytes([PUBACK]) + encode_length(2) + packet_id)


class Broker(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="minimal MQTT 3.1.1 broker for local development (use EMQX in production)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--host", default="0.0.0.0", help="bind address")
    parser.add_argument("--port", type=int, default=1883, help="bind port")
    parser.add_argument("--quiet", action="store_true", help="only print errors")
    args = parser.parse_args(argv)

    state = BrokerState()
    state.verbose = not args.quiet

    handler = type("BoundHandler", (MqttHandler,), {"state": state})
    with Broker((args.host, args.port), handler) as server:
        state.log("mini MQTT broker listening on %s:%d (Ctrl+C to stop)" % (args.host, args.port))
        state.log("point the dashboard at this address, then run tools/node_sim.py")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            state.log("stopping; stats=%s" % state.stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
