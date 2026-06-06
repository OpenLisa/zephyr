#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0

import argparse
import pathlib
import struct
import sys


LAYOUTS = (
    {
        "product": b"ARCS",
        "product_end": 340,
        "header": 320,
        "size": 324,
        "checksum": 380,
    },
    {
        "product": b"VENUSA",
        "product_end": 294,
        "header": 272,
        "size": 276,
        "checksum": 332,
    },
)


def find_layout(data):
    for layout in LAYOUTS:
        product = layout["product"]
        start = layout["product_end"] - len(product)
        end = layout["product_end"]

        if len(data) >= end and bytes(data[start:end]) == product:
            return layout

    return None


def patch_image(path):
    data = bytearray(path.read_bytes())
    layout = find_layout(data)

    if layout is None:
        products = ", ".join(item["product"].decode("ascii") for item in LAYOUTS)
        raise RuntimeError(f"unsupported OpenLISA image header; expected one of: {products}")

    image_size = len(data)
    struct.pack_into("<I", data, layout["size"], image_size)

    sum_v = sum(data[:layout["header"]])
    sum_h = sum(data[layout["header"]:layout["checksum"]])
    sum_v += sum_h + (sum_h & 0xFF) + (sum_h >> 8)

    data[layout["checksum"]:layout["checksum"] + 4] = bytes(
        (
            sum_h & 0xFF,
            (sum_h >> 8) & 0xFF,
            sum_v & 0xFF,
            (sum_v >> 8) & 0xFF,
        )
    )

    path.write_bytes(data)
    print(
        "Patched OpenLISA boot header: "
        f"product={layout['product'].decode('ascii')} size={image_size}"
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
