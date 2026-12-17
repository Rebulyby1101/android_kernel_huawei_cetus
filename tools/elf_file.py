# SPDX-License-Identifier: Apache-2.0
"""Small ELF reader for captured Android libraries and kernel modules."""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class Section:
    name: str
    kind: int
    offset: int
    size: int
    link: int
    entry_size: int


@dataclass(frozen=True)
class DynamicSymbol:
    """A dynamic symbol with numeric ELF binding and visibility values."""
    name: str
    value: int
    section_index: int
    binding: int
    visibility: int


class ElfFile:
    def __init__(self, data):
        self.data = data
        if len(data) < 52 or data[:4] != b"\x7fELF":
            raise ValueError("Expected an ELF file")
        self.bits = {1: 32, 2: 64}.get(data[4])
        self.endian = {1: "<", 2: ">"}.get(data[5])
        if self.bits is None or self.endian is None or data[6] != 1:
            raise ValueError("Unsupported ELF encoding")
        self.machine = self.unpack("H", 18)[0]
        if self.bits == 64:
            offset = self.unpack("Q", 40)[0]
            entry_size, count, string_index = self.unpack("HHH", 58)
            section_format = "IIQQQQIIQQ"
        else:
            offset = self.unpack("I", 32)[0]
            entry_size, count, string_index = self.unpack("HHH", 46)
            section_format = "IIIIIIIIII"
        if not offset or not count or string_index == 0xffff:
            raise ValueError("ELF section table is absent or uses extended indices")
        if entry_size < struct.calcsize(self.endian + section_format):
            raise ValueError("Invalid ELF section header size")
        self.slice(offset, entry_size * count)
        records = [self.unpack(section_format, offset + i * entry_size)
                   for i in range(count)]
        if string_index >= count:
            raise ValueError("Invalid ELF section name table")
        strings = self.slice(records[string_index][4], records[string_index][5])
        self.sections = [Section(self.string(strings, r[0]), r[1], r[4], r[5], r[6], r[9])
                         for r in records]
        for section in self.sections:
            if section.kind != 8:  # SHT_NOBITS has no file payload.
                self.slice(section.offset, section.size)
        self.by_name = {s.name: s for s in self.sections}

    def slice(self, offset, size):
        if offset < 0 or size < 0 or offset + size > len(self.data):
            raise ValueError("ELF field extends beyond the file")
        return self.data[offset:offset + size]

    def unpack(self, format_string, offset):
        size = struct.calcsize(self.endian + format_string)
        return struct.unpack(self.endian + format_string, self.slice(offset, size))

    @staticmethod
    def string(data, offset):
        if offset < 0 or offset >= len(data):
            raise ValueError("Invalid ELF string offset")
        end = data.find(b"\0", offset)
        if end < 0:
            raise ValueError("Unterminated ELF string")
        return data[offset:end].decode("utf-8")

    def section_data(self, name):
        section = self.by_name.get(name)
        if section is None:
            return b""
        return self.slice(section.offset, section.size)

    def symbols(self):
        for name, value, index, _, _ in self._symbol_records(2):  # SHT_SYMTAB
            yield name, value, index

    def dynamic_symbols(self):
        """Yield DynamicSymbol records from SHT_DYNSYM in table order.

        Records include the null symbol and undefined symbols. An undefined
        symbol has section_index == 0. Numeric binding values include
        STB_LOCAL (0), STB_GLOBAL (1) and STB_WEAK (2). Visibility is the
        low two bits of st_other, from STV_DEFAULT (0) to STV_PROTECTED (3).
        """
        for name, value, index, info, other in self._symbol_records(11):  # SHT_DYNSYM
            yield DynamicSymbol(name=name, value=value, section_index=index,
                                binding=info >> 4, visibility=other & 3)

    def _symbol_records(self, section_kind):
        for section in self.sections:
            if section.kind != section_kind:
                continue
            if section.link >= len(self.sections):
                raise ValueError("Invalid ELF symbol string table")
            strings_section = self.sections[section.link]
            strings = self.slice(strings_section.offset, strings_section.size)
            format_string = "IBBHQQ" if self.bits == 64 else "IIIBBH"
            size = struct.calcsize(self.endian + format_string)
            if section.entry_size < size or section.size % section.entry_size:
                raise ValueError("Invalid ELF symbol table size")
            for offset in range(section.offset, section.offset + section.size, section.entry_size):
                values = self.unpack(format_string, offset)
                if self.bits == 64:
                    name, info, other, index, value, _ = values
                else:
                    name, value, _, info, other, index = values
                yield self.string(strings, name), value, index, info, other

    def needed_libraries(self):
        section = self.by_name.get(".dynamic")
        if section is None:
            return []
        if section.link >= len(self.sections):
            raise ValueError("Invalid ELF dynamic string table")
        strings_section = self.sections[section.link]
        strings = self.slice(strings_section.offset, strings_section.size)
        format_string = "qQ" if self.bits == 64 else "iI"
        size = struct.calcsize(self.endian + format_string)
        if section.size % size:
            raise ValueError("Invalid ELF dynamic table size")
        needed = []
        for offset in range(section.offset, section.offset + section.size, size):
            tag, value = self.unpack(format_string, offset)
            if tag == 0:
                break
            if tag == 1:
                needed.append(self.string(strings, value))
        return needed
