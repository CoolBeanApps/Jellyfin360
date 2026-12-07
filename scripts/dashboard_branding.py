#!/usr/bin/env python3
"""Build and inspect this title's SPA/XDBF dashboard artwork.

The binary layout is documented by the primary readers in FreeStyle Dash's
Freestyle/Tools/XEX/SPA.{h,cpp} and Xenia's kernel/util/xdbf_utils.{h,cc}.
No executable code or Microsoft resources are copied into this database.
"""
import argparse
import hashlib
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = 0x4A463336
TITLE = "Unofficial JFIN 360"
ASSET = Path("media/branding/dashboard.spa")


def write_object(source, output):
    """A plain PowerPC COFF data section, placed by the native SDK linker.

    It is not COMDAT, so /OPT:REF does not discard the section. No runtime code
    or relocations are generated. The Xbox COFF container is little-endian;
    the enclosed SPA records retain their big-endian encoding.
    """
    data = (source / ASSET).read_bytes()
    entries(data)
    header = struct.pack("<HHIIIHH", 0x1F2, 1, 0, 0, 0, 0, 0)
    section = struct.pack("<8sIIIIIIHHI", b"4A463336", 0, 0, len(data), 60, 0, 0, 0, 0, 0x40000040)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(header + section + data)
    return output


def pe_resource_info(path):
    """Find the linker-assigned section without moving any executable data."""
    data = path.read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("Expected the native linked PE")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Invalid linked PE header")
    machine, count = struct.unpack_from("<HH", data, pe + 4)
    optional = struct.unpack_from("<H", data, pe + 20)[0]
    if machine != 0x1F2 or optional < 64 or pe + 24 + optional + count * 40 > len(data):
        raise ValueError("Invalid native PE section table")
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    found = []
    for at in range(pe + 24 + optional, pe + 24 + optional + count * 40, 40):
        if data[at:at + 8] != b"4A463336":
            continue
        virtual, rva, raw_size, raw_offset = struct.unpack_from("<IIII", data, at + 8)
        if not virtual or virtual > raw_size or raw_offset + raw_size > len(data):
            raise ValueError("Invalid linked dashboard section")
        found.append({"name": "4A463336", "address": base + rva,
                      "size": virtual, "sha256": hashlib.sha256(data[raw_offset:raw_offset + virtual]).hexdigest()})
    if len(found) != 1:
        raise ValueError("The linker did not retain exactly one dashboard resource")
    return found[0]


def make_spa(icon, marketplace, title=TITLE):
    def png(data, size):
        if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) > 65536:
            raise ValueError("Dashboard artwork must be a PNG smaller than 64 KiB")
        if len(data) < 33 or struct.unpack_from(">II", data, 16) != (size, size):
            raise ValueError("Incorrect dashboard image dimensions")
        return data
    name = title.encode("utf-8")
    if not name or len(name) > 255:
        raise ValueError("Invalid dashboard title")
    entries = [(1, 0x58535443, struct.pack(">4sIII", b"XSTC", 1, 16, 1)),
               (2, 0x8000, png(icon, 64)), (2, 0x8004, png(marketplace, 128))]
    strings = struct.pack(">4sIIHHH", b"XSTR", 1, 18 + len(name), 1, 0x8000, len(name)) + name
    # The brand name is invariant across the twelve dashboard language IDs.
    entries += [(3, language, strings) for language in range(1, 13)]
    header = struct.pack(">4sIIIII", b"XDBF", 1, len(entries), len(entries), 0, 0)
    table, content = bytearray(), bytearray()
    for namespace, identity, data in entries:
        table += struct.pack(">HQII", namespace, identity, len(content), len(data))
        content += data
    return header + table + content


def entries(spa):
    if len(spa) < 24:
        raise ValueError("Truncated dashboard resource")
    magic, version, maximum, used, free_max, free_used = struct.unpack_from(">4sIIIII", spa)
    start = 24 + maximum * 18 + free_max * 8
    if magic != b"XDBF" or version != 1 or used > maximum or free_used > free_max or start > len(spa):
        raise ValueError("Invalid dashboard database")
    result = {}
    for index in range(used):
        namespace, identity, offset, size = struct.unpack_from(">HQII", spa, 24 + index * 18)
        if offset > len(spa) - start or size > len(spa) - start - offset or (namespace, identity) in result:
            raise ValueError("Invalid dashboard entry bounds")
        result[namespace, identity] = spa[start + offset:start + offset + size]
    return result


def title_from_spa(spa, language=1):
    block = entries(spa).get((3, language), b"")
    if len(block) < 14:
        raise ValueError("Missing dashboard title language")
    magic, version, size, count = struct.unpack_from(">4sIIH", block)
    if magic != b"XSTR" or version != 1 or size != len(block):
        raise ValueError("Invalid dashboard string table")
    cursor = 14
    for _ in range(count):
        if cursor + 4 > len(block):
            raise ValueError("Truncated dashboard string")
        identity, length = struct.unpack_from(">HH", block, cursor)
        cursor += 4
        if length > len(block) - cursor:
            raise ValueError("Truncated dashboard title")
        value = block[cursor:cursor + length].decode("utf-8")
        cursor += length
        if identity == 0x8000:
            return value
    raise ValueError("Dashboard title not found")


def resource_from_xex(data, title_id=TITLE_ID):
    """Read our unencrypted raw/basic XEX, following its mapped resource address."""
    def be(offset):
        if offset < 0 or offset + 4 > len(data):
            raise ValueError("Truncated XEX field")
        return struct.unpack_from(">I", data, offset)[0]
    if data[:4] != b"XEX2" or len(data) < 24:
        raise ValueError("Expected a homebrew XEX")
    payload, security, count = be(8), be(16), be(20)
    if count > 256 or 24 + count * 8 > security or security + 0x184 > payload or payload > len(data):
        raise ValueError("Invalid XEX header bounds")
    headers = {be(24 + n * 8): be(28 + n * 8) for n in range(count)}
    table = headers.get(0x000002FF)
    fmt = headers.get(0x000003FF)
    if table is None or fmt is None or table + 4 > payload or fmt + 8 > payload:
        raise ValueError("XEX has no dashboard resource table")
    execution = headers.get(0x00040006)
    if execution is None or be(execution + 12) != title_id:
        raise ValueError("Dashboard title ID does not match the executable")
    table_size = be(table)
    if table_size < 4 or (table_size - 4) % 16 or table + table_size > payload:
        raise ValueError("Invalid XEX resource table")
    wanted = ("%08X" % title_id).encode("ascii")
    matches = [n for n in range(table + 4, table + table_size, 16) if data[n:n + 8] == wanted]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate title dashboard resource")
    at = matches[0]
    address, size = be(at + 8), be(at + 12)
    image_base = be(security + 0x110)
    if address < image_base or not size:
        raise ValueError("Invalid mapped dashboard resource")
    offset = address - image_base
    encryption, compression = struct.unpack_from(">HH", data, fmt + 4)
    if encryption or compression not in (0, 1):
        raise ValueError("Dashboard verification requires a plaintext raw/basic XEX")
    if compression == 0:
        if offset + size > len(data) - payload:
            raise ValueError("Dashboard resource exceeds the image")
        return data[payload + offset:payload + offset + size]
    descriptor_size = be(fmt)
    if descriptor_size < 8 or (descriptor_size - 8) % 8 or fmt + descriptor_size > payload:
        raise ValueError("Invalid basic image descriptor")
    mapped, stored, result = 0, payload, bytearray()
    end = offset + size
    for n in range(fmt + 8, fmt + descriptor_size, 8):
        block, zeros = be(n), be(n + 4)
        if block > len(data) - stored:
            raise ValueError("Truncated basic image block")
        begin, stop = max(offset, mapped), min(end, mapped + block)
        if begin < stop:
            result += data[stored + begin - mapped:stored + stop - mapped]
        mapped += block
        begin, stop = max(offset, mapped), min(end, mapped + zeros)
        if begin < stop:
            result += bytes(stop - begin)
        mapped += zeros
        stored += block
    if len(result) != size:
        raise ValueError("Dashboard resource exceeds the mapped image")
    return bytes(result)


def verify(source, executable):
    expected = (source / ASSET).read_bytes()
    actual = resource_from_xex(executable.read_bytes())
    if actual != expected:
        raise ValueError("Executable dashboard logo differs from source artwork")
    records = entries(actual)
    if records[2, 0x8000] != (source / "media/branding/dashboard-64.png").read_bytes():
        raise ValueError("Dashboard icon differs from the approved asset")
    if records[2, 0x8004] != (source / "media/branding/dashboard-128.png").read_bytes():
        raise ValueError("Dashboard marketplace icon differs from the approved asset")
    if any(title_from_spa(actual, language) != TITLE for language in range(1, 13)):
        raise ValueError("Dashboard title differs between languages")
    return {"dashboard_resource_sha256": hashlib.sha256(actual).hexdigest(),
            "dashboard_icon_sha256": hashlib.sha256(records[2, 0x8000]).hexdigest(),
            "dashboard_title": TITLE}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    base = a.source / "media/branding"
    spa = make_spa((base / "dashboard-64.png").read_bytes(), (base / "dashboard-128.png").read_bytes())
    if a.check:
        if (a.source / ASSET).read_bytes() != spa:
            p.error("Regenerate dashboard.spa after changing the dashboard images")
    else:
        (a.source / ASSET).write_bytes(spa)
    print("Dashboard title metadata and approved PNG assets match")
