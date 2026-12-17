#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Prepare pinned Huawei MAS sources, stock layout, and assembly configuration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request


def sha256(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def source_matches(path, entry):
    return path.is_file() and path.stat().st_size == entry['size'] and sha256(path) == entry['sha256']


def populate_cache(metadata, archive, cache):
    entries = {entry['path']: entry for entry in metadata['files']}
    if all(source_matches(cache / Path(name).name, entry) for name, entry in entries.items()):
        return
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.is_file():
        download = archive.with_suffix(archive.suffix + '.partial')
        print(f"Downloading {metadata['filename']}", flush=True)
        request = urllib.request.Request(metadata['download_url'], headers={'User-Agent': 'Mate50-Port/1.0'})
        with urllib.request.urlopen(request, timeout=120) as response, download.open('wb') as target:
            shutil.copyfileobj(response, target, length=1024 * 1024)
        if download.stat().st_size != metadata['size'] or sha256(download) != metadata['sha256']:
            raise ValueError('Huawei source archive download failed its pinned size/SHA-256 checks')
        download.replace(archive)
    if archive.stat().st_size != metadata['size'] or sha256(archive) != metadata['sha256']:
        raise ValueError(f'Huawei source archive does not match the pinned release: {archive}')
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cetus-mas-', dir=cache.parent) as temporary:
        staging = Path(temporary)
        with tarfile.open(archive, mode='r|gz') as package:
            for member in package:
                name = member.name.removeprefix('./')
                if name not in entries:
                    continue
                entry = entries[name]
                if not member.isfile() or member.size != entry['size']:
                    raise ValueError(f'Unexpected source archive entry: {name}')
                source = package.extractfile(member)
                if source is None:
                    raise ValueError(f'Cannot read source archive entry: {name}')
                with source, (staging / Path(name).name).open('wb') as target:
                    shutil.copyfileobj(source, target)
        for name, entry in entries.items():
            if not source_matches(staging / Path(name).name, entry):
                raise ValueError(f'Missing or mismatched MAS source: {name}')
        cache.mkdir(parents=True, exist_ok=True)
        for source in staging.iterdir():
            os.replace(source, cache / source.name)


def prepared_source(cache, entry):
    contents = (cache / Path(entry['path']).name).read_bytes()
    preparation = entry.get('preparation', entry)
    for replacement in preparation.get('replacements', []):
        before, after = replacement['before'].encode(), replacement['after'].encode()
        if contents.count(before) != 1:
            raise ValueError(f"Cannot locate the pinned source context: {entry['path']}")
        contents = contents.replace(before, after, 1)
    if (len(contents) != preparation['size'] or
            hashlib.sha256(contents).hexdigest() != preparation['sha256']):
        raise ValueError(f"Prepared MAS source failed its size/SHA-256 checks: {entry['path']}")
    return contents


def stock_header_update(kernel, metadata):
    entry = metadata['header']
    target = kernel / entry['path']
    contents = target.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()
    if digest == entry['prepared_sha256']:
        return None
    if digest != entry['original_sha256']:
        raise ValueError(f'The staged stock-layout header has local changes: {target}')
    before, after = entry['before'].encode(), entry['after'].encode()
    if contents.count(before) != 1:
        raise ValueError(f'Cannot locate the pinned stock-layout context: {target}')
    prepared = contents.replace(before, after, 1)
    if hashlib.sha256(prepared).hexdigest() != entry['prepared_sha256']:
        raise ValueError(f'Stock-layout preparation failed its SHA-256 check: {target}')
    return prepared


def shadow_stack_update(kernel, entry):
    target = kernel / entry['path']
    contents = target.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()
    if digest == entry['prepared_sha256']:
        return None
    if digest != entry['original_sha256']:
        raise ValueError(f'The staged MAS assembly has local changes: {target}')
    for replacement in entry['replacements']:
        before, after = replacement['before'].encode(), replacement['after'].encode()
        if contents.count(before) != replacement['count']:
            raise ValueError(f'Cannot locate the pinned shadow-stack instructions: {target}')
        contents = contents.replace(before, after)
    if hashlib.sha256(contents).hexdigest() != entry['prepared_sha256']:
        raise ValueError(f'MAS assembly preparation failed its SHA-256 check: {target}')
    return contents


def glink_event_abi_update(kernel):
    target = kernel / 'drivers/huawei_platform/usb/pd/hw_pd.c'
    contents = target.read_bytes()
    before = (
        b'\tcase POWER_NE_HW_PD_BC12_RESULT:\n'
        b'\t\tuem_check_charger_type(*((u32 *)data));\n'
        b'\t\tbreak;'
    )
    after = (
        b'\tcase POWER_NE_HW_PD_BC12_RESULT:\n'
        b'\t\t/* The stock CET-AL00 module reports GLINK status as event 147 with no data. */\n'
        b'\t\tif (!data) {\n'
        b'\t\t\tpd_dpm_set_glink_status();\n'
        b'\t\t\tbreak;\n'
        b'\t\t}\n'
        b'\t\tuem_check_charger_type(*((u32 *)data));\n'
        b'\t\tbreak;'
    )
    if contents.count(after) == 1:
        return None
    if contents.count(before) != 1:
        raise ValueError(f'Cannot locate the pinned USB-PD event ABI context: {target}')
    return target, contents.replace(before, after, 1)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernel-dir', type=Path, required=True)
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    metadata = json.loads((repo / 'mas-source.json').read_text())
    kernel = args.kernel_dir.resolve()
    if not (kernel / 'Makefile').is_file() or not (kernel / 'block/Makefile').is_file():
        parser.error('kernel-dir must be the staged Huawei common kernel tree')
    layout = json.loads((repo / 'stock-layout.json').read_text())
    header_update = stock_header_update(kernel, layout)
    assembly_update = shadow_stack_update(kernel, layout['shadow_call_stack'])
    glink_update = glink_event_abi_update(kernel)
    archive = args.archive or repo / 'reference' / metadata['filename']
    cache = repo / 'out/_cache' / ('mas-' + metadata['sha256'])
    populate_cache(metadata, archive, cache)
    targets = [(kernel / Path(entry['path']).relative_to('Code_Opensource/kernel/common'),
                entry, prepared_source(cache, entry)) for entry in metadata['files']]
    # Check all destinations before replacing any translation unit.
    for target, entry, contents in targets:
        if (target.exists() and not source_matches(target, entry) and
                target.read_bytes() != contents):
            raise ValueError(f'The staged MAS source has local changes: {target}')
        if not target.exists() and not target.with_suffix('.S').is_file():
            raise ValueError(f'Missing expected Huawei MAS translation unit: {target}')
    if glink_update is not None:
        target, contents = glink_update
        pending = target.with_name(target.name + '.partial')
        pending.write_bytes(contents)
        shutil.copymode(target, pending)
        pending.replace(target)
    if assembly_update is not None:
        target = kernel / layout['shadow_call_stack']['path']
        pending = target.with_name(target.name + '.partial')
        pending.write_bytes(assembly_update)
        shutil.copymode(target, pending)
        pending.replace(target)
    if header_update is not None:
        target = kernel / layout['header']['path']
        pending = target.with_name(target.name + '.partial')
        pending.write_bytes(header_update)
        shutil.copymode(target, pending)
        pending.replace(target)
    for target, entry, contents in targets:
        if not target.exists() or target.read_bytes() != contents:
            pending = target.with_suffix('.c.partial')
            pending.write_bytes(contents)
            pending.replace(target)
        # Select C explicitly, including when an existing output used the .S rule.
        target.with_suffix('.S').unlink(missing_ok=True)
    print(f"Staged {len(metadata['files'])} verified Huawei MAS C sources, stock perf-event layout, configuration-aware assembly, and CET-AL00 GLINK ABI handling in {kernel}", flush=True)


if __name__ == '__main__':
    main()
