# SPDX-License-Identifier: Apache-2.0
"""Build complete AVB hash images for the unlocked Cetus bootloader."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def add_hash_footer(payload, stock_path, partition, avbtool=None):
    stock_path = Path(stock_path)
    stock = stock_path.read_bytes()
    if stock[-64:-60] != b'AVBf':
        raise ValueError(f'Factory {partition} image is missing its AVB footer')
    requested_tool = str(avbtool or os.environ.get('AVBTOOL', 'avbtool'))
    tool_path = Path(shutil.which(requested_tool) or requested_tool).resolve()
    if not tool_path.is_file():
        raise FileNotFoundError('Set AVBTOOL or --avbtool to the AOSP avbtool.py path')
    specification = importlib.util.spec_from_file_location('cetus_avbtool', tool_path)
    if specification is None or specification.loader is None:
        raise ValueError(f'AVBTOOL must refer to a Python avbtool.py script: {tool_path}')
    tool = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(tool)
    footer = tool.AvbFooter(stock[-tool.AvbFooter.SIZE:])
    header = tool.AvbVBMetaHeader(stock[footer.vbmeta_offset:footer.vbmeta_offset + tool.AvbVBMetaHeader.SIZE])
    descriptor_start = footer.vbmeta_offset + tool.AvbVBMetaHeader.SIZE + header.authentication_data_block_size + header.descriptors_offset
    descriptor_end = descriptor_start + header.descriptors_size
    if descriptor_end > footer.vbmeta_offset + footer.vbmeta_size:
        raise ValueError('Factory AVB descriptors exceed the VBMeta bounds')
    descriptors = tool.parse_descriptors(stock[descriptor_start:descriptor_end])
    hashes = [descriptor for descriptor in descriptors if isinstance(descriptor, tool.AvbHashDescriptor)]
    if len(hashes) != 1 or hashes[0].partition_name != partition:
        raise ValueError(f'Factory AVB hash descriptor does not identify {partition}')
    stock_hash = hashes[0]
    if stock_hash.flags & ~1:
        raise ValueError(f'Unsupported factory AVB hash flags: {stock_hash.flags}')
    command = [sys.executable, str(tool_path), 'add_hash_footer', '--partition_name', partition,
               '--partition_size', str(len(stock)), '--algorithm', 'NONE',
               '--hash_algorithm', stock_hash.hash_algorithm, '--salt', stock_hash.salt.hex(),
               '--rollback_index', str(header.rollback_index),
               '--rollback_index_location', str(header.rollback_index_location),
               '--flags', str(header.flags)]
    if stock_hash.flags & 1:
        command.append('--do_not_use_ab')
    properties = []
    for descriptor in descriptors:
        if isinstance(descriptor, tool.AvbPropertyDescriptor):
            value = descriptor.value.decode('utf-8')
            command.extend(['--prop', descriptor.key + ':' + value])
            properties.append({'key': descriptor.key, 'value': value})
        elif not isinstance(descriptor, tool.AvbHashDescriptor):
            raise ValueError(f'Unsupported factory AVB descriptor: {type(descriptor).__name__}')
    with tempfile.TemporaryDirectory(prefix='cetus-avb-') as directory:
        image = Path(directory) / (partition + '.img')
        image.write_bytes(payload)
        try:
            subprocess.run([*command, '--image', str(image)], check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as error:
            details = (error.stderr or error.stdout or '').strip()
            raise ValueError(f'AVB footer generation failed for {partition}: {details}') from error
        verification = subprocess.run([sys.executable, str(tool_path), 'verify_image', '--image', str(image)],
                                      check=True, capture_output=True, text=True)
        result = image.read_bytes()
    if len(result) != len(stock) or result[:len(payload)] != payload or result[-64:-60] != b'AVBf':
        raise ValueError('AVB packaging changed the payload or partition layout')
    new_footer = tool.AvbFooter(result[-tool.AvbFooter.SIZE:])
    if new_footer.original_image_size != len(payload) or new_footer.vbmeta_offset < len(payload):
        raise ValueError('AVB metadata overlaps the new payload')
    report = {'partition': partition, 'algorithm': 'NONE', 'authentication': 'unsigned AVB for unlocked bootloader',
              'partition_size': len(result), 'payload_size': len(payload),
              'stock_vbmeta_offset': footer.vbmeta_offset, 'vbmeta_offset': new_footer.vbmeta_offset,
              'vbmeta_size': new_footer.vbmeta_size, 'hash_algorithm': stock_hash.hash_algorithm,
              'properties': properties, 'avbtool_sha256': hashlib.sha256(tool_path.read_bytes()).hexdigest(),
              'verification': verification.stdout.strip(), 'device_boot': 'unverified'}
    return result, report
