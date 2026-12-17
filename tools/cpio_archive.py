# SPDX-License-Identifier: Apache-2.0
"""Read and write Android newc ramdisks without extracting untrusted paths."""
from dataclasses import dataclass
import gzip
from pathlib import Path, PurePosixPath
import shutil
import stat
import struct
import subprocess


@dataclass(frozen=True)
class Entry:
    name: str
    mode: int
    uid: int
    gid: int
    data: bytes

    @property
    def is_file(self):
        return stat.S_ISREG(self.mode)


def _decompress_lz4_legacy(data):
    try:
        import lz4.block
    except ImportError as error:
        raise ValueError('Legacy LZ4 ramdisk requires lz4 on PATH or the Python lz4 package.') from error

    block_size_limit = 8 * 1024 * 1024
    offset = 4
    output = bytearray()
    while offset < len(data):
        if len(data) - offset < 4:
            raise ValueError('Truncated legacy LZ4 block header')
        compressed_size = struct.unpack_from('<I', data, offset)[0]
        offset += 4
        if compressed_size == 0:
            if data[offset:].strip(b'\0'):
                raise ValueError('Unexpected data after legacy LZ4 terminator')
            break
        if compressed_size > len(data) - offset:
            raise ValueError('Truncated legacy LZ4 block')
        compressed = data[offset:offset + compressed_size]
        block = lz4.block.decompress(compressed, uncompressed_size=block_size_limit)
        if not block or len(block) > block_size_limit:
            raise ValueError('Invalid legacy LZ4 block size')
        output.extend(block)
        offset += compressed_size

    if not output:
        raise ValueError('Legacy LZ4 ramdisk contains no data blocks')
    return bytes(output)


def _compress_lz4_legacy(data):
    try:
        import lz4.block
    except ImportError as error:
        raise ValueError('Legacy LZ4 ramdisk requires lz4 on PATH or the Python lz4 package.') from error

    block_size_limit = 8 * 1024 * 1024
    output = bytearray(b'\x02\x21\x4c\x18')
    for offset in range(0, len(data), block_size_limit):
        block = data[offset:offset + block_size_limit]
        compressed = lz4.block.compress(
            block, mode='high_compression', compression=12, store_size=False)
        output.extend(struct.pack('<I', len(compressed)))
        output.extend(compressed)
    return bytes(output)


def decompress(data):
    if data.startswith(b'\x1f\x8b'):
        return gzip.decompress(data)
    if data.startswith((b'\x02\x21\x4c\x18', b'\x04\x22\x4d\x18')):
        executable = shutil.which('lz4')
        if executable:
            return subprocess.run([executable, '-dc'], input=data,
                                  capture_output=True, check=True).stdout
        if data.startswith(b'\x02\x21\x4c\x18'):
            return _decompress_lz4_legacy(data)
        try:
            import lz4.frame
        except ImportError as error:
            raise ValueError('LZ4 ramdisk requires lz4 on PATH or the Python lz4 package.') from error
        return lz4.frame.decompress(data)
    return data


def compression_format(data):
    """Return the Android ramdisk compression format used by *data*."""
    if data.startswith(b'\x1f\x8b'):
        return 'gzip'
    if data.startswith((b'\x02\x21\x4c\x18', b'\x04\x22\x4d\x18')):
        return 'lz4'
    return 'none'


def compress(data, format_name):
    """Compress a newc archive using an Android-compatible ramdisk format."""
    if format_name == 'none':
        return data
    if format_name == 'gzip':
        return gzip.compress(data, compresslevel=9, mtime=0)
    if format_name == 'lz4':
        executable = shutil.which('lz4')
        if executable:
            result = subprocess.run([executable, '-l', '-12', '-c'], input=data,
                                    capture_output=True, check=True)
            return result.stdout
        return _compress_lz4_legacy(data)
    raise ValueError(f'Unsupported ramdisk compression format: {format_name}')


def entries(data):
    offset = 0
    while offset < len(data):
        if data[offset:offset + 6] == bytes(6):
            if data[offset:].strip(b'\0'):
                raise ValueError(f'Unexpected data after newc padding at {offset}')
            raise ValueError('Missing newc trailer')
        header = data[offset:offset + 110]
        if len(header) != 110 or header[:6] not in (b'070701', b'070702'):
            raise ValueError(f'Invalid newc header at offset {offset}')
        values = [int(header[6 + i * 8:14 + i * 8], 16) for i in range(13)]
        mode, uid, gid, size, name_size = values[1], values[2], values[3], values[6], values[11]
        name_end = offset + 110 + name_size
        if name_size < 1 or name_end > len(data) or data[name_end - 1] != 0:
            raise ValueError('Invalid newc filename')
        name = data[offset + 110:name_end - 1].decode('utf-8')
        offset = (name_end + 3) & ~3
        if offset + size > len(data):
            raise ValueError(f'Truncated newc file {name}')
        payload = data[offset:offset + size]
        offset = (offset + size + 3) & ~3
        if name == 'TRAILER!!!':
            return
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name:
            raise ValueError(f'Unsafe newc path {name}')
        if header[:6] == b'070702' and sum(payload) & 0xffffffff != values[12]:
            raise ValueError(f'Invalid newc checksum for {name}')
        yield Entry(str(path), mode, uid, gid, payload)
    raise ValueError('Missing newc trailer')


def read(path):
    return list(entries(decompress(Path(path).read_bytes())))


def write(archive_entries):
    """Create a deterministic newc archive of files, directories and symlinks."""
    members = {}
    for entry in archive_entries:
        path = PurePosixPath(entry.name)
        if (path.is_absolute() or '..' in path.parts or '\\' in entry.name
                or '\0' in entry.name or not entry.name or str(path) == 'TRAILER!!!'):
            raise ValueError(f'Unsafe newc path {entry.name!r}')
        name = str(path)
        if name in members:
            raise ValueError(f'Duplicate newc path {name}')
        if stat.S_IFMT(entry.mode) not in (stat.S_IFREG, stat.S_IFDIR, stat.S_IFLNK):
            raise ValueError(f'Unsupported newc file type for {name}')
        if stat.S_ISDIR(entry.mode) and entry.data:
            raise ValueError(f'Directory {name} has a payload')
        members[name] = Entry(name, entry.mode, entry.uid, entry.gid, entry.data)
    for entry in list(members.values()):
        for parent in PurePosixPath(entry.name).parents:
            name = str(parent)
            if name == '.':
                continue
            if name in members and not stat.S_ISDIR(members[name].mode):
                raise ValueError(f'Parent {name} is not a directory')
            members.setdefault(name, Entry(name, stat.S_IFDIR | 0o755, 0, 0, b''))
    output = bytearray()
    ordered = sorted(members.values(), key=lambda entry: entry.name)
    ordered.append(Entry('TRAILER!!!', 0, 0, 0, b''))
    for inode, entry in enumerate(ordered, 1):
        name = entry.name.encode('utf-8') + b'\0'
        fields = (inode, entry.mode, entry.uid, entry.gid,
                  2 if stat.S_ISDIR(entry.mode) else 1, 0, len(entry.data),
                  0, 0, 0, 0, len(name), 0)
        if any(value < 0 or value > 0xffffffff for value in fields):
            raise ValueError(f'newc field is out of range for {entry.name}')
        output.extend(b'070701' + ''.join(f'{value:08x}' for value in fields).encode('ascii'))
        output.extend(name)
        output.extend(bytes(-len(output) % 4))
        output.extend(entry.data)
        output.extend(bytes(-len(output) % 4))
    output.extend(bytes(-len(output) % 512))
    return bytes(output)
