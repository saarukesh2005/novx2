"""Read the game serial (e.g. SLUS-20946) from a PS2 disc image.

The serial is in SYSTEM.CNF on the disc: `BOOT2 = cdrom0:\\SLUS_209.46;1`.
Supports plain 2048-byte ISOs and raw 2352-byte BIN images.
"""

from __future__ import annotations

import re
import sys
from array import array
from functools import reduce
from operator import xor
from pathlib import Path
from typing import BinaryIO, Optional

PVD_SECTOR = 16
MAX_CNF_BYTES = 4096
BOOT_RE = re.compile(r"BOOT2?\s*=\s*cdrom0?:\\?([A-Z]{4})[_-](\d{3})\.(\d{2})", re.IGNORECASE)

# (sector size, offset of user data inside each sector)
LAYOUTS = ((2048, 0), (2352, 24), (2352, 16))


class _Disc:
    def __init__(self, fh: BinaryIO, sector_size: int, data_offset: int):
        self.fh = fh
        self.sector_size = sector_size
        self.data_offset = data_offset

    def read(self, lba: int, length: int) -> bytes:
        out = bytearray()
        sector = lba
        while len(out) < length:
            self.fh.seek(sector * self.sector_size + self.data_offset)
            chunk = self.fh.read(2048)
            if not chunk:
                break
            out.extend(chunk)
            sector += 1
        return bytes(out[:length])


def _open_layout(fh: BinaryIO) -> Optional[_Disc]:
    for size, offset in LAYOUTS:
        fh.seek(PVD_SECTOR * size + offset)
        header = fh.read(6)
        if len(header) == 6 and header[1:6] == b"CD001":
            return _Disc(fh, size, offset)
    return None


def _find_in_root(disc: _Disc, wanted: str) -> Optional[tuple[int, int]]:
    pvd = disc.read(PVD_SECTOR, 2048)
    root = pvd[156:190]
    root_lba = int.from_bytes(root[2:6], "little")
    root_len = int.from_bytes(root[10:14], "little")
    data = disc.read(root_lba, min(root_len, 64 * 2048))
    pos = 0
    while pos < len(data):
        rec_len = data[pos]
        if rec_len == 0:
            pos = (pos // 2048 + 1) * 2048  # records never cross sector edges
            continue
        name_len = data[pos + 32]
        name = data[pos + 33 : pos + 33 + name_len].decode("ascii", "ignore").upper()
        if name.split(";")[0] == wanted:
            lba = int.from_bytes(data[pos + 2 : pos + 6], "little")
            size = int.from_bytes(data[pos + 10 : pos + 14], "little")
            return lba, size
        pos += rec_len
    return None


BOOT_FILE_RE = re.compile(r"BOOT2?\s*=\s*cdrom0?:\\?([^;\r\n]+)", re.IGNORECASE)
MAX_ELF_BYTES = 48 * 1024 * 1024


def elf_crc(data: bytes) -> int:
    """PCSX2's game CRC: XOR of every 32-bit little-endian word of the boot program (ElfObject::GetCRC)."""
    words = array("I")
    if words.itemsize != 4:  # pragma: no cover - every supported platform has 4-byte unsigned int
        raise RuntimeError("unexpected platform word size")
    words.frombytes(data[: len(data) - len(data) % 4])
    if sys.byteorder == "big":  # pragma: no cover
        words.byteswap()
    return reduce(xor, words, 0)


def read_boot_info(path: Path) -> tuple[Optional[str], Optional[str]]:
    """(serial, crc) of a PS2 disc image, e.g. ("SLUS-20946", "2C6BE434"). Either may be None."""
    try:
        with path.open("rb") as fh:
            disc = _open_layout(fh)
            if not disc:
                return None, None
            found = _find_in_root(disc, "SYSTEM.CNF")
            if not found:
                return None, None
            cnf = disc.read(found[0], min(found[1], MAX_CNF_BYTES)).decode("ascii", "ignore")
            serial = parse_serial(cnf)
            boot = BOOT_FILE_RE.search(cnf)
            if not boot:
                return serial, None
            elf_name = boot.group(1).strip().lstrip("\\").split("\\")[-1].upper()
            elf = _find_in_root(disc, elf_name)
            if not elf or elf[1] > MAX_ELF_BYTES:
                return serial, None
            return serial, f"{elf_crc(disc.read(elf[0], elf[1])):08X}"
    except (OSError, IndexError, ValueError):
        return None, None


def parse_serial(cnf_text: str) -> Optional[str]:
    match = BOOT_RE.search(cnf_text)
    if not match:
        return None
    prefix, a, b = match.groups()
    return f"{prefix.upper()}-{a}{b}"


def read_serial(path: Path) -> Optional[str]:
    try:
        with path.open("rb") as fh:
            disc = _open_layout(fh)
            if not disc:
                return None
            found = _find_in_root(disc, "SYSTEM.CNF")
            if not found:
                return None
            lba, size = found
            text = disc.read(lba, min(size, MAX_CNF_BYTES)).decode("ascii", "ignore")
            return parse_serial(text)
    except (OSError, IndexError, ValueError):
        return None
