#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inspect Android v3/v4 boot images and repack Huawei Cetus split images."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from avb_image import add_hash_footer
import struct

PAGE_SIZE = 4096
PARTITION_SIZES = {
    'boot': 67108864,
    'ramdisk': 2097152,
    'recovery': 67108864,
    'recovery_ramdisk': 41943040,
    'recovery_vendor': 33554432,
}
RAMDISK_PARTITIONS = {'ramdisk', 'recovery_ramdisk', 'recovery_vendor'}


def align(size, page=PAGE_SIZE):
    return (size + page - 1) // page * page


@dataclass(frozen=True)
class BootImage:
    header: bytes
    version: int
    kernel: bytes
    ramdisk: bytes
    signature: bytes

    @classmethod
    def parse(cls, data):
        if len(data) < PAGE_SIZE or data[:8] != b'ANDROID!':
            raise ValueError('Expected an Android boot image')
        kernel_size, ramdisk_size, _, header_size = struct.unpack_from('<4I', data, 8)
        version = struct.unpack_from('<I', data, 40)[0]
        if version not in (3, 4):
            raise ValueError(f'Unsupported boot header version {version}')
        expected_header_size = 1584 if version == 4 else 1580
        if header_size != expected_header_size:
            raise ValueError(f'Invalid v{version} header size {header_size}')
        ramdisk_offset = PAGE_SIZE + align(kernel_size)
        signature_offset = ramdisk_offset + align(ramdisk_size)
        signature_size = struct.unpack_from('<I', data, 1580)[0] if version == 4 else 0
        end = signature_offset + signature_size
        if end > len(data):
            raise ValueError('Boot payload extends beyond image')
        return cls(data[:PAGE_SIZE], version,
                   data[PAGE_SIZE:PAGE_SIZE + kernel_size],
                   data[ramdisk_offset:ramdisk_offset + ramdisk_size],
                   data[signature_offset:end])

    def repack(self, kernel, ramdisk):
        header = bytearray(self.header)
        struct.pack_into('<2I', header, 8, len(kernel), len(ramdisk))
        if self.version == 4:
            struct.pack_into('<I', header, 1580, 0)
        # The original signature covers the original payload.
        return (bytes(header) + kernel + bytes(align(len(kernel)) - len(kernel))
                + ramdisk + bytes(align(len(ramdisk)) - len(ramdisk)))

    def describe(self):
        os_version = struct.unpack_from('<I', self.header, 16)[0]
        return {'format': 'boot', 'header_version': self.version,
                'header_size': struct.unpack_from('<I', self.header, 20)[0],
                'page_size': PAGE_SIZE, 'os_version_raw': os_version,
                'kernel_size': len(self.kernel), 'ramdisk_size': len(self.ramdisk),
                'signature_size': len(self.signature),
                'kernel_sha256': hashlib.sha256(self.kernel).hexdigest(),
                'ramdisk_sha256': hashlib.sha256(self.ramdisk).hexdigest(),
                'cmdline': self.header[44:1580].split(b'\0', 1)[0].decode('utf-8')}


def vendor_ramdisk(data):
    if len(data) < 2128 or data[:8] != b'VNDRBOOT':
        raise ValueError('Expected a vendor_boot v4 image')
    version, page = struct.unpack_from('<2I', data, 8)
    ramdisk_size = struct.unpack_from('<I', data, 24)[0]
    header_size = struct.unpack_from('<I', data, 2096)[0]
    dtb_size = struct.unpack_from('<I', data, 2100)[0]
    if version != 4 or header_size != 2128 or page < 2128 or page & (page - 1):
        raise ValueError('Unsupported vendor_boot layout')
    start = align(header_size, page)
    dtb_start = start + align(ramdisk_size, page)
    table_size, table_count, entry_size, bootconfig_size = struct.unpack_from('<4I', data, 2112)
    bootconfig_start = dtb_start + align(dtb_size, page) + align(table_size, page)
    if bootconfig_start + bootconfig_size > len(data) or table_count * entry_size != table_size:
        raise ValueError('Truncated vendor_boot payload')
    return data[start:start + ramdisk_size], data[dtb_start:dtb_start + dtb_size], {
        'format': 'vendor_boot', 'header_version': version, 'page_size': page,
        'ramdisk_size': ramdisk_size, 'dtb_size': dtb_size,
        'ramdisk_table_entries': table_count, 'bootconfig_size': bootconfig_size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    inspect_parser = commands.add_parser('inspect')
    inspect_parser.add_argument('image', type=Path)
    unpack_parser = commands.add_parser('unpack')
    unpack_parser.add_argument('image', type=Path)
    unpack_parser.add_argument('--output', type=Path, required=True)
    pack_parser = commands.add_parser('pack')
    pack_parser.add_argument('--stock', type=Path, required=True)
    pack_parser.add_argument('--partition', choices=PARTITION_SIZES, required=True)
    pack_parser.add_argument('--kernel', type=Path)
    pack_parser.add_argument('--ramdisk', type=Path)
    pack_parser.add_argument('--output', type=Path, required=True)
    pack_parser.add_argument('--avbtool', help='AOSP avbtool.py path, defaults to AVBTOOL or PATH')
    args = parser.parse_args()
    if args.command in ('inspect', 'unpack'):
        data = args.image.read_bytes()
        if data.startswith(b'VNDRBOOT'):
            ramdisk, dtb, report = vendor_ramdisk(data)
            payloads = {'vendor_ramdisk': ramdisk, 'dtb': dtb}
        else:
            image = BootImage.parse(data)
            report = image.describe()
            payloads = {'kernel': image.kernel, 'ramdisk': image.ramdisk,
                        'boot_signature': image.signature}
        report['image_size'] = len(data)
        report['avb_footer_present'] = data[-64:-60] == b'AVBf'
        if args.command == 'unpack':
            args.output.mkdir(parents=True, exist_ok=True)
            for name, payload in payloads.items():
                (args.output / name).write_bytes(payload)
            (args.output / 'image.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report, indent=2))
        return
    if args.kernel is None and args.ramdisk is None:
        parser.error('pack requires --kernel or --ramdisk')
    stock = BootImage.parse(args.stock.read_bytes())
    kernel = args.kernel.read_bytes() if args.kernel else stock.kernel
    ramdisk = args.ramdisk.read_bytes() if args.ramdisk else stock.ramdisk
    if (args.partition in RAMDISK_PARTITIONS) != (len(kernel) == 0):
        parser.error(f'{args.partition} kernel layout does not match the captured Cetus partition')
    if not ramdisk:
        parser.error('Cetus boot images require a ramdisk payload')
    packed = stock.repack(kernel, ramdisk)
    if len(packed) > PARTITION_SIZES[args.partition]:
        parser.error(f'Image size {len(packed)} exceeds {args.partition} capacity')
    if args.output.resolve() in {args.stock.resolve(), *(p.resolve() for p in (args.kernel, args.ramdisk) if p)}:
        parser.error('Output must have a distinct path from all inputs')
    packed, avb_report = add_hash_footer(packed, args.stock, args.partition, args.avbtool)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(packed)
    report = BootImage.parse(packed).describe()
    report.update({'partition': args.partition, 'partition_size': PARTITION_SIZES[args.partition],
                   'image_size': len(packed), 'image_sha256': hashlib.sha256(packed).hexdigest(),
                   'signature_state': 'unsigned AVB hash image for bootloader-unlocked bring-up',
                   'avb': avb_report})
    args.output.with_suffix(args.output.suffix + '.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
