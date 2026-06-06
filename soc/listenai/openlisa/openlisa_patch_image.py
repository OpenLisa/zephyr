#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0

import argparse
from dataclasses import dataclass
import pathlib
import struct
import sys
from typing import ClassVar, NamedTuple


UINT32_SIZE = 4
UINT32_MASK = 0xFFFFFFFF


# Firmware Header map
#
#     | --------------------------------- |
# 0x0 |           vector_table_t          | <-- reset_vector(interrupt_vectors[0]) 4 bytes
#     |                                   | <-- interrupt_vectors[1:(interrupt_numbers-1)] * 4 bytes
#     | --------------------------------- |
#     |         listenai_fw_header        |
#     |                                   | <-- header_mark[2]                     2 bytes
#     |                                   | <-- header_version[2]                  2 bytes
#     |                                   | <-- image_size                         4 bytes
#     |                                   | <-- vector_base                        4 bytes
#     |                                   | <-- image_version[3]                   3 bytes
#     |                                   | <-- image_flags                        1 byte
#     |                                   | <-- image_name[12]                    12 bytes
#     |                                   | <-- patch_offset                       2 bytes
#     |                                   | <-- gpt_offset                         2 bytes
#     |                                   | <-- reserved[7]                       28 bytes
#     |                                   | <-- header_checksum                    2 bytes
#     |                                   | <-- vector_checksum                    2 bytes
#     | --------------------------------- |
#     |         ...............           |
#     |                                   |   :           application code          :
#     | --------------------------------- |
@dataclass(frozen=True)
class OpenLISAFirmwareHeader:
    header_mark: bytes
    header_version: bytes
    image_size: int
    vector_base: int
    image_version: bytes
    image_flags: int
    image_name: bytes
    patch_offset: int
    gpt_offset: int
    reserved: tuple[int, ...]
    header_checksum: int
    vector_checksum: int

    STRUCT: ClassVar[struct.Struct] = struct.Struct("<2s2sII3sB12sHH7IHH")
    SIZE: ClassVar[int] = STRUCT.size

    HEADER_MARK_OFFSET: ClassVar[int] = 0
    HEADER_VERSION_OFFSET: ClassVar[int] = 2
    IMAGE_SIZE_OFFSET: ClassVar[int] = 4
    VECTOR_BASE_OFFSET: ClassVar[int] = 8
    IMAGE_VERSION_OFFSET: ClassVar[int] = 12
    IMAGE_FLAGS_OFFSET: ClassVar[int] = 15
    IMAGE_NAME_OFFSET: ClassVar[int] = 16
    IMAGE_NAME_SIZE: ClassVar[int] = 12
    PATCH_OFFSET_OFFSET: ClassVar[int] = 28
    GPT_OFFSET_OFFSET: ClassVar[int] = 30
    RESERVED_OFFSET: ClassVar[int] = 32
    HEADER_CHECKSUM_OFFSET: ClassVar[int] = 60
    VECTOR_CHECKSUM_OFFSET: ClassVar[int] = 62

    @classmethod
    def unpack_from(cls, data, offset):
        fields = cls.STRUCT.unpack_from(data, offset)
        return cls(
            header_mark=fields[0],
            header_version=fields[1],
            image_size=fields[2],
            vector_base=fields[3],
            image_version=fields[4],
            image_flags=fields[5],
            image_name=fields[6],
            patch_offset=fields[7],
            gpt_offset=fields[8],
            reserved=tuple(fields[9:16]),
            header_checksum=fields[16],
            vector_checksum=fields[17],
        )


if OpenLISAFirmwareHeader.SIZE != 64:
    raise RuntimeError("unexpected OpenLISA firmware header size")


class ChipInfo(NamedTuple):
    name: str
    interrupt_numbers: int


class ImageLayout(NamedTuple):
    chip: ChipInfo
    header_offset: int
    header: OpenLISAFirmwareHeader

    @property
    def image_size_offset(self):
        return self.header_offset + OpenLISAFirmwareHeader.IMAGE_SIZE_OFFSET

    @property
    def header_checksum_offset(self):
        return self.header_offset + OpenLISAFirmwareHeader.HEADER_CHECKSUM_OFFSET

    @property
    def image_name(self):
        return decode_name(self.header.image_name)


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

    if chip.interrupt_numbers <= 0 or len(data) < header_offset + OpenLISAFirmwareHeader.SIZE:
        return None

    header = OpenLISAFirmwareHeader.unpack_from(data, header_offset)
    chip_name = chip.name.encode("ascii")[:OpenLISAFirmwareHeader.IMAGE_NAME_SIZE]

    if header.image_name[:len(chip_name)] != chip_name:
        return None

    return header


def find_layout(data):
    for chip in CHIP_LISTS:
        header = detect_chip_by_header_name(data, chip)
        if header is None:
            continue

        return ImageLayout(
            chip=chip,
            header_offset=chip.interrupt_numbers * UINT32_SIZE,
            header=header,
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
