#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Generate the exact tested IPC3 computed-DMIC message, without accessing hardware."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from common import ROOT, LOCK


def generate():
    c = json.loads((ROOT / "hardware/gigabyte-a16.json").read_text())["capture"]
    if (c["microphones"], c["channels"], c["sample_rate_hz"]) != (["A", "B"], 2, 48000):
        raise ValueError("This generator only supports A+B stereo 48 kHz")
    if c["physical_pdm_controller"] not in (0, 1):
        raise ValueError("Unsupported PDM controller index")
    clock = c["io_clock_hz"] // c["clock_divisor"]
    if clock != c["pdm_clock_hz"] or clock != 2400000:
        raise ValueError("Unexpected microphone clock")
    packet = bytearray(216)
    struct.pack_into("<IIIIHBB", packet, 0, len(packet), 0x80010000, 2, 0, 6, 0, 0)
    # SOF v2.2 dai.h: the union starts at 52. dai_index=0 is the logical
    # FIFO; the physical PDM controller ID is a separate field at byte 124.
    struct.pack_into("<IIIIIIHHHHIIII", packet, 52,
                     0, 1, clock, clock, c["sample_rate_hz"], 0,
                     32, 32, c["duty_min_percent"], c["duty_max_percent"], 1, 0, 0, 0)
    struct.pack_into("<I10H", packet, 120, 0, c["physical_pdm_controller"], 1, 1, 0, 0,
                     c["clock_edge"], c["clock_skew"], 0, 0, 0)
    if c["physical_pdm_controller"] == 1 and hashlib.sha256(packet).hexdigest() != LOCK["dai_config_sha256"]:
        raise ValueError("Generated DAI message differs from the hardware-tested bytes")
    generate.pdm_index = c["physical_pdm_controller"]
    return bytes(packet)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tools/generate-dai.py OUTPUT.bin")
    Path(sys.argv[1]).write_bytes(generate())
    print("Generated 216-byte PDM%d A+B IPC3 message." % generate.pdm_index)
