#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare captured stock module symbol CRCs against a rebuilt kernel."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tarfile

from elf_file import ElfFile
from cpio_archive import read as read_ramdisk


def module_files(paths):
    for path in paths:
        if path.is_dir():
            for module in sorted(path.rglob("*.ko")):
                yield str(module), module.read_bytes()
        elif tarfile.is_tarfile(path):
            with tarfile.open(path) as archive:
                for member in archive:
                    if member.isfile() and member.name.endswith(".ko"):
                        yield f"{path}!{member.name}", archive.extractfile(member).read()
        elif ".cpio" in path.suffixes:
            for member in read_ramdisk(path):
                if member.is_file and member.name.endswith(".ko"):
                    yield f"{path}!{member.name}", member.data
        elif path.suffix == ".ko":
            yield str(path), path.read_bytes()
        else:
            raise ValueError(f"Expected a module, directory, tar archive, or cpio ramdisk: {path}")


def read_module(origin, data):
    elf = ElfFile(data)
    if elf.machine != 183 or elf.bits != 64 or elf.endian != "<":
        raise ValueError(f"Expected an AArch64 little-endian module: {origin}")
    info = {}
    for field in elf.section_data(".modinfo").split(b"\0"):
        if b"=" in field:
            key, value = field.split(b"=", 1)
            info.setdefault(key.decode(), []).append(value.decode())
    versions = elf.section_data("__versions")
    if len(versions) % 64:
        raise ValueError(f"Invalid __versions section: {origin}")
    imports = {}
    for offset in range(0, len(versions), 64):
        crc = struct.unpack_from("<Q", versions, offset)[0]
        name = versions[offset + 8:offset + 64].split(b"\0", 1)[0].decode()
        imports[name] = crc & 0xffffffff
    exports = {name[6:]: value & 0xffffffff for name, value, index in elf.symbols()
               if name.startswith("__crc_") and index == 0xfff1}
    return {"origin": origin, "sha256": hashlib.sha256(data).hexdigest(),
            "vermagic": info.get("vermagic", [""])[0],
            "name": info.get("name", [Path(origin).stem])[0],
            "imports": imports, "exports": exports,
            "signature_present": data.endswith(b"~Module signature appended~\n")}


def check(symvers, modules, kernel_vermagic):
    kernel_exports = {}
    for number, line in enumerate(symvers.read_text().splitlines(), 1):
        fields = line.split()
        if len(fields) < 3:
            raise ValueError(f"Malformed Module.symvers line {number}")
        kernel_exports[fields[1]] = int(fields[0], 16)
    module_exports = {}
    conflicts = []
    for module in modules:
        for name, crc in module["exports"].items():
            previous = module_exports.get(name)
            if previous is not None and previous != crc:
                conflicts.append({"symbol": name, "first_crc": hex(previous), "other_crc": hex(crc)})
            module_exports[name] = crc
    all_exports = {**module_exports, **kernel_exports}
    reports = []
    for module in modules:
        mismatches = []
        missing = []
        compared = 0
        for name, crc in module["imports"].items():
            if name not in all_exports:
                missing.append(name)
            elif all_exports[name] != crc:
                mismatches.append({"symbol": name, "module_crc": hex(crc),
                                   "provider_crc": hex(all_exports[name]),
                                   "provider": "rebuilt kernel" if name in kernel_exports else "stock module"})
            else:
                compared += 1
        versioned = bool(module["imports"]) and "modversions" in kernel_vermagic.split()
        actual_magic = module["vermagic"]
        expected_magic = kernel_vermagic
        if versioned:
            actual_magic = actual_magic[actual_magic.find(" "):]
            expected_magic = expected_magic[expected_magic.find(" "):]
        vermagic_ok = actual_magic == expected_magic
        reports.append({key: value for key, value in module.items() if key not in ("imports", "exports")} | {
            "import_count": len(module["imports"]), "matched_crcs": compared,
            "vermagic_matches": vermagic_ok,
            "release_ignored_for_modversions": versioned, "crc_mismatches": mismatches,
            "unresolved_symbols": missing,
            "crc_check_passed": bool(module["imports"]) and vermagic_ok and not mismatches and not missing})
    return {"kernel_vermagic": kernel_vermagic, "kernel_export_count": len(kernel_exports),
            "stock_module_export_count": len(module_exports), "module_count": len(reports),
            "conflicting_stock_exports": conflicts,
            "all_crc_checks_passed": bool(reports) and not conflicts and all(r["crc_check_passed"] for r in reports),
            "scope": "Static Linux MODVERSIONS-aware vermagic and symbol CRC checks. Module loading and signature verification require separate validation.",
            "modules": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symvers", type=Path, required=True)
    parser.add_argument("--modules", type=Path, nargs="+", required=True)
    magic = parser.add_mutually_exclusive_group(required=True)
    magic.add_argument("--vermagic", help="Exact full vermagic string from the rebuilt kernel; preserve existing whitespace")
    magic.add_argument("--reference-module", type=Path, help="A module produced by the rebuilt kernel")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    modules = {}
    for origin, data in module_files(args.modules):
        digest = hashlib.sha256(data).hexdigest()
        if digest not in modules:
            modules[digest] = read_module(origin, data)
    kernel_vermagic = args.vermagic
    if args.reference_module:
        kernel_vermagic = read_module(str(args.reference_module), args.reference_module.read_bytes())["vermagic"]
    report = check(args.symvers, list(modules.values()), kernel_vermagic)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "modules"}, indent=2))
    print(f"Full report: {args.output}")
    raise SystemExit(0 if report["all_crc_checks_passed"] else 1)


if __name__ == "__main__":
    main()
