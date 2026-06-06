#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0

import argparse
import pathlib
import struct
import sys


HEADER_MARK = b"Hr"
HEADER_SIZE = 64
IMAGE_SIZE_OFFSET = 4
IMAGE_NAME_OFFSET = 16
IMAGE_NAME_SIZE = 12
HEADER_CHECKSUM_OFFSET = 60

CHIPS = (
    ("VENUS", 48),
    ("VEGA", 48),
    ("VEGAH", 52),
    ("ARCS", 80),
    ("MARS", 40),
    ("APUS", 44),
    ("VENUSA", 68),
    ("SPICA", 52),
)


def find_layout(data):
    for name, interrupt_count in CHIPS:
        header = interrupt_count * 4
        image_name_start = header + IMAGE_NAME_OFFSET
        image_name_end = image_name_start + IMAGE_NAME_SIZE
        header_end = header + HEADER_SIZE

        if len(data) < header_end:
            continue

        image_name = bytes(data[image_name_start:image_name_end])
        if not image_name.startswith(name.encode("ascii")):
            continue

        if bytes(data[header:header + len(HEADER_MARK)]) != HEADER_MARK:
            continue

        return {
            "name": name,
            "interrupt_count": interrupt_count,
            "header": header,
            "size": header + IMAGE_SIZE_OFFSET,
            "checksum": header + HEADER_CHECKSUM_OFFSET,
            "image_name": image_name.rstrip(b"\0").decode("ascii", errors="replace"),
        }

    return None


def calculate_checksum(data, header, checksum):
    sum_v = sum(data[:header])
    sum_h = sum(data[header:checksum])

    sum_v += sum_h + (sum_h & 0xFF) + (sum_h >> 8)
    return (sum_h & 0xFFFF) | ((sum_v & 0xFFFF) << 16)


def patch_image(path):
    data = bytearray(path.read_bytes())
    layout = find_layout(data)

    if layout is None:
        chips = ", ".join(name for name, _ in CHIPS)
        raise RuntimeError(f"unsupported OpenLISA image header; expected one of: {chips}")

    image_size = len(data)
    struct.pack_into("<I", data, layout["size"], image_size)

    checksum = calculate_checksum(data, layout["header"], layout["checksum"])
    struct.pack_into("<I", data, layout["checksum"], checksum)

    path.write_bytes(data)
    print(
        "Patched OpenLISA image header: "
        f"chip={layout['name']} "
        f"interrupts={layout['interrupt_count']} "
        f"image={layout['image_name']} "
        f"size={image_size}"
    )


def main(argv):
    parser = argparse.ArgumentParser(description="Patch an OpenLISA boot image header.")
    parser.add_argument("image", type=pathlib.Path)
    args = parser.parse_args(argv)

    patch_image(args.image)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
