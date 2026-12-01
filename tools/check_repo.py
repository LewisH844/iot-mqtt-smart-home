#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repository sanity checker — runs in CI and locally.

Checks two things that are easy to break and painful to notice by hand:

1. **Layout** — every firmware module still has the files the docs promise
   (``Src/main.c``, ``Inc/main.h``, ``STM32G030.ioc``, ``MDK-ARM/STM32G030.uvprojx``),
   the host project keeps its ``.pro`` / ``.ui``, and the root meta files exist.
2. **Relative links** — every ``[text](relative/path)`` in Markdown resolves to a
   real file. Anchors (``#section``) are ignored, external URLs are skipped.

Usage::

    python tools/check_repo.py           # human readable, exit code 1 on failure
    python tools/check_repo.py --quiet   # only print problems
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Iterable, List, Tuple

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

FIRMWARE_MODULES = ("temp-hum", "light", "fan", "beep", "lock")

FIRMWARE_REQUIRED = (
    "Src/main.c",
    "Src/app_system.c",
    "Src/esp8266.c",
    "Src/bsp_esp8266.c",
    "Src/fs_protocol.c",
    "Src/fs_crc.c",
    "Inc/main.h",
    "Inc/esp8266.h",
    "Inc/fs_protocol.h",
    "Inc/fs_crc.h",
    "STM32G030.ioc",
    "MDK-ARM/STM32G030.uvprojx",
    "MDK-ARM/startup_stm32g030xx.s",
)

HOST_REQUIRED = (
    "host/qt-mqtt-dashboard/1110MqttProject.pro",
    "host/qt-mqtt-dashboard/main.cpp",
    "host/qt-mqtt-dashboard/mainwindow.cpp",
    "host/qt-mqtt-dashboard/mainwindow.h",
    "host/qt-mqtt-dashboard/mainwindow.ui",
    "host/qt-mqtt-dashboard/MyStyle.qss",
    "host/qt-mqtt-dashboard/QSS.qrc",
)

ROOT_REQUIRED = (
    "README.md",
    "README.en.md",
    "LICENSE",
    "NOTICE.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "CHANGELOG.md",
    "docs/architecture.md",
    "docs/protocol.md",
    "docs/build.md",
    "docs/hardware.md",
    "docs/roadmap.md",
    "docs/assets/architecture.svg",
    "docs/assets/protocol-frame.svg",
    "docs/assets/firmware-layers.svg",
    "docs/assets/screenshot-dashboard.png",
    "tools/fs21.py",
    "tools/node_sim.py",
    "tools/mini_broker.py",
    "tools/check_repo.py",
    "tools/encoding/gbk2utf8.ps1",
    ".github/workflows/ci.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
)

# [text](target "title") — capture the target only
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#", "data:")


def check_required(errors: List[str]) -> int:
    checked = 0
    for relative in ROOT_REQUIRED:
        checked += 1
        if not os.path.exists(os.path.join(REPO_ROOT, relative)):
            errors.append("missing required file: %s" % relative)

    for relative in HOST_REQUIRED:
        checked += 1
        if not os.path.exists(os.path.join(REPO_ROOT, relative)):
            errors.append("missing host file: %s" % relative)

    for module in FIRMWARE_MODULES:
        base = os.path.join("firmware", module)
        if not os.path.isdir(os.path.join(REPO_ROOT, base)):
            errors.append("missing firmware module: %s" % base)
            continue
        for relative in FIRMWARE_REQUIRED:
            checked += 1
            if not os.path.exists(os.path.join(REPO_ROOT, base, relative)):
                errors.append("missing firmware file: %s/%s" % (base, relative))
    return checked


def iter_markdown_files() -> Iterable[str]:
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "Drivers", "node_modules", "__pycache__", ".pytest_cache"}]
        for name in files:
            if name.lower().endswith(".md"):
                yield os.path.join(root, name)


def check_links(errors: List[str]) -> int:
    checked = 0
    for path in iter_markdown_files():
        try:
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
        except UnicodeDecodeError:
            errors.append("markdown is not valid UTF-8: %s" % os.path.relpath(path, REPO_ROOT))
            continue

        for target in MARKDOWN_LINK.findall(text):
            if target.startswith(SKIP_PREFIXES):
                continue
            # strip anchor and query
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            # absolute-from-repo paths start with '/'
            if clean.startswith("/"):
                resolved = os.path.join(REPO_ROOT, clean.lstrip("/"))
            else:
                resolved = os.path.normpath(os.path.join(os.path.dirname(path), clean))
            checked += 1
            if not os.path.exists(resolved):
                errors.append(
                    "broken link in %s: %s"
                    % (os.path.relpath(path, REPO_ROOT).replace(os.sep, "/"), target)
                )
    return checked


def check_no_gbk_leftovers(errors: List[str]) -> int:
    """Firmware sources in the repo must be UTF-8 (the GBK originals stay outside)."""
    checked = 0
    for module in FIRMWARE_MODULES:
        directory = os.path.join(REPO_ROOT, "firmware", module)
        if not os.path.isdir(directory):
            continue
        for root, _dirs, files in os.walk(directory):
            for name in files:
                if not name.lower().endswith((".c", ".h")):
                    continue
                path = os.path.join(root, name)
                checked += 1
                try:
                    with open(path, "rb") as handle:
                        handle.read().decode("utf-8")
                except UnicodeDecodeError:
                    errors.append(
                        "not UTF-8 (GBK leftover?): %s"
                        % os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")
                    )
    return checked


def main(argv: Tuple[str, ...] = ()) -> int:
    parser = argparse.ArgumentParser(description="check repository layout and Markdown links")
    parser.add_argument("--quiet", action="store_true", help="only print problems")
    args = parser.parse_args(list(argv) or None)

    errors: List[str] = []
    files_checked = check_required(errors)
    links_checked = check_links(errors)
    sources_checked = check_no_gbk_leftovers(errors)

    if errors:
        print("repository check FAILED (%d problem(s)):" % len(errors))
        for problem in errors:
            print("  - %s" % problem)
        return 1

    if not args.quiet:
        print("repository check OK")
        print("  required files : %d" % files_checked)
        print("  markdown links : %d" % links_checked)
        print("  firmware .c/.h : %d (all UTF-8)" % sources_checked)
    return 0


if __name__ == "__main__":
    sys.exit(main(tuple(sys.argv[1:])))
