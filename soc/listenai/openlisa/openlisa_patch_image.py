#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0

import argparse
import pathlib
import struct
import sys
from typing import NamedTuple


UINT32_SIZE = 4
UINT32_MASK = 0xFFFFFFFF
HEADER_SIZE = 64
IMAGE_SIZE_OFFSET = 4
IMAGE_NAME_OFFSET = 16
IMAGE_NAME_SIZE = 12
HEADER_CHECKSUM_OFFSET = 60


class ChipInfo(NamedTuple):
    name: str
    interrupt_numbers: int


class ImageLayout(NamedTuple):
    chip: ChipInfo
    header_offset: int
    image_size_offset: int
    header_checksum_offset: int
    image_name: str


CHIP_LISTS = (
    ChipInfo("VENUS", 48),
    ChipInfo("VEGA", 48),
    ChipInfo("VEGAH", 52),
    ChipInfo("ARCS", 80),
    ChipInfo("MARS", 40),
    ChipInfo("APUS", 44),
    ChipInfo("VENUSA", 68),
    ChipInfo("SPICA", 52),
)


def decode_name(name):
    return name.split(b"\0", 1)[0].decode("ascii", errors="replace")


def detect_chip_by_header_name(data, chip):
    header_offset = chip.interrupt_numbers * UINT32_SIZE
    image_name_offset = header_offset + IMAGE_NAME_OFFSET
    image_name_end = image_name_offset + IMAGE_NAME_SIZE

    if chip.interrupt_numbers <= 0 or len(data) < image_name_end:
        return None

    image_name = bytes(data[image_name_offset:image_name_end])
    chip_name = chip.name.encode("ascii")[:IMAGE_NAME_SIZE]

    if image_name[:len(chip_name)] != chip_name:
        return None

    return image_name


def find_layout(data):
    for chip in CHIP_LISTS:
        image_name = detect_chip_by_header_name(data, chip)
        if image_name is None:
            continue

        header_offset = chip.interrupt_numbers * UINT32_SIZE
        if len(data) < header_offset + HEADER_SIZE:
            continue

        return ImageLayout(
            chip=chip,
            header_offset=header_offset,
            image_size_offset=header_offset + IMAGE_SIZE_OFFSET,
            header_checksum_offset=header_offset + HEADER_CHECKSUM_OFFSET,
            image_name=decode_name(image_name),
        )

    return None


def calculate_checksum(data, image_header_offset, header_checksum_offset):
    sum_v = 0
    sum_h = 0

    for offset in range(header_checksum_offset):
        if offset < image_header_offset:
            sum_v = (sum_v + data[offset]) & UINT32_MASK
        else:
            sum_h = (sum_h + data[offset]) & UINT32_MASK

    sum_v = (sum_v + sum_h + (sum_h & 0xFF) + (sum_h >> 8)) & UINT32_MASK
    return (sum_h & 0xFFFF) | ((sum_v & 0xFFFF) << 16)


def patch_image(path):
    data = bytearray(path.read_bytes())
    layout = find_layout(data)

    if layout is None:
        chips = ", ".join(chip.name for chip in CHIP_LISTS)
        raise RuntimeError(f"unsupported OpenLISA image header; expected one of: {chips}")

    image_size = len(data)
    struct.pack_into("<I", data, layout.image_size_offset, image_size & UINT32_MASK)

    checksum = calculate_checksum(data, layout.header_offset, layout.header_checksum_offset)
    struct.pack_into("<I", data, layout.header_checksum_offset, checksum)

    path.write_bytes(data)
    print(
        "Patched OpenLISA image header: "
        f"chip={layout.chip.name} "
        f"interrupts={layout.chip.interrupt_numbers} "
        f"image={layout.image_name} "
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
