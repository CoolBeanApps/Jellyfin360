"""Exercise dashboard metadata and raw/basic XEX resource-address validation."""
from pathlib import Path
import hashlib
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as E

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "scripts"))
import dashboard_branding as branding


def xex_fixture(resource, basic=False, address=0x82000080):
    image = b"MZ" + bytes(126) + resource
    payload, security, fmt, resources, execution = 0x400, 0x100, 0x300, 0x340, 0x380
    data = bytearray(payload)
    struct.pack_into(">4sIIIII", data, 0, b"XEX2", 0, payload, 0, security, 3)
    struct.pack_into(">IIIIII", data, 24, 0x2FF, resources, 0x3FF, fmt, 0x40006, execution)
    struct.pack_into(">I", data, security + 0x110, 0x82000000)
    struct.pack_into(">I", data, execution + 12, branding.TITLE_ID)
    struct.pack_into(">I8sII", data, resources, 20, b"4A463336", address, len(resource))
    if basic:
        # A zero-fill hole before the resource makes file offset != mapped offset.
        struct.pack_into(">IHHIIII", data, fmt, 24, 0, 1, 2, 126, len(resource), 0)
        data += image[:2] + resource
    else:
        struct.pack_into(">IHH", data, fmt, 8, 0, 0)
        data += image
    return data


class DashboardBrandingTests(unittest.TestCase):
    def setUp(self):
        self.spa = (R / branding.ASSET).read_bytes()

    def test_logo_database_contains_exact_approved_pngs_and_all_title_languages(self):
        records = branding.entries(self.spa)
        for identity, size in [(0x8000, 64), (0x8004, 128)]:
            expected = (R / f"media/branding/dashboard-{size}.png").read_bytes()
            self.assertEqual(records[2, identity], expected)
            self.assertEqual(struct.unpack_from(">II", expected, 16), (size, size))
            self.assertLess(len(expected), 65536)
        for language in range(1, 13):
            self.assertEqual(branding.title_from_spa(self.spa, language), "Jellyfin 360")
        self.assertEqual(records[1, 0x58535443], struct.pack(">4sIII", b"XSTC", 1, 16, 1))

    def test_dashboard_thumbnails_keep_the_complete_approved_lockup(self):
        from PIL import Image
        with Image.open(R / "media/branding/jfin360-logo.png") as master:
            self.assertEqual(master.width, master.height)
            for size in [64, 128]:
                expected = master.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
                with Image.open(R / f"media/branding/dashboard-{size}.png") as actual:
                    self.assertEqual(actual.convert("RGBA").tobytes(), expected.tobytes())

    def test_dashboard_cover_has_a_portrait_and_an_aurora_boxart_slot(self):
        from PIL import Image
        assets = R / "media/branding"
        with Image.open(assets / "dashboard-cover.png") as cover:
            self.assertEqual(cover.width * 3, cover.height * 2)
        asset = (assets / f"GC{branding.TITLE_ID:08X}.asset").read_bytes()
        magic, version, size, slots = struct.unpack_from(">4sIII", asset)
        self.assertEqual((magic, version, size, slots), (b"RXEA", 1, len(asset) - 2048, 1 << 2))
        geometry = struct.unpack_from(">I", asset, 28 + 2 * 64 + 40)[0]
        self.assertEqual(((geometry & 0x1FFF) + 1, (geometry >> 13) + 1), (900, 600))

    def test_resource_is_found_through_sdk_header_address_in_raw_and_basic_images(self):
        for basic in [False, True]:
            self.assertEqual(branding.resource_from_xex(xex_fixture(self.spa, basic)), self.spa)

    def test_truncated_resource_and_mismatched_title_id_are_rejected(self):
        for basic in [False, True]:
            with self.assertRaises(ValueError):
                branding.resource_from_xex(xex_fixture(self.spa, basic)[:-1])
        data = xex_fixture(self.spa)
        struct.pack_into(">I", data, 0x380 + 12, 0x12345678)
        with self.assertRaisesRegex(ValueError, "title ID"):
            branding.resource_from_xex(data)
        with self.assertRaises(ValueError):
            branding.resource_from_xex(xex_fixture(self.spa, address=0x81000000))

    def test_invalid_database_offsets_and_duplicate_records_are_rejected(self):
        broken = bytearray(self.spa)
        struct.pack_into(">I", broken, 24 + 10, 0xFFFFFFFF)
        with self.assertRaises(ValueError):
            branding.entries(broken)
        broken = bytearray(self.spa)
        broken[42:60] = broken[24:42]
        with self.assertRaises(ValueError):
            branding.entries(broken)

    def test_image_conversion_uses_the_title_resource_and_main_has_ci(self):
        xml = E.parse(R / "xbmc360/xex.xml")
        section = xml.find('section[@name="4A463336"]')
        self.assertIsNotNone(section)
        self.assertEqual(section.get("file"), "..\\media\\branding\\dashboard.spa")
        self.assertIn('dashboard_resource=pe_resource_info', (R / "scripts/build_native.py").read_text())
        self.assertIn('write_object(a.source', (R / "scripts/wibo_link.py").read_text())
        self.assertIn('branches: [main, direct-jellyfin]', (R / '.github/workflows/direct-host-tests.yml').read_text())

    def test_configure_adds_verified_resource_metadata_and_preserves_other_resources(self):
        from configure_xex import configure, digest
        for existing in [False, True]:
            data = xex_fixture(self.spa)
            # Minimal valid native PE header for the existing configure guard.
            struct.pack_into('<I', data, 0x400 + 0x3C, 0x40)
            data[0x440:0x444] = b'PE\0\0'
            struct.pack_into('<H', data, 0x444, 0x1F2)
            data[24:0x100] = bytes(0x100 - 24)
            headers = [(0x3FF, 0x300), (0x40006, 0x380)]
            if existing:
                headers.insert(0, (0x2FF, 0x340))
                data[0x344:0x34C] = b'OTHERRES'
            struct.pack_into('>I', data, 20, len(headers))
            for index, (key, value) in enumerate(headers):
                struct.pack_into('>II', data, 24 + index * 8, key, value)
            data[0x264:0x278] = digest(data, 0x100, 0x400)
            metadata = dict(name='4A463336', address=0x82000080, size=len(self.spa),
                            sha256=hashlib.sha256(self.spa).hexdigest())
            with tempfile.TemporaryDirectory() as directory:
                source, output = Path(directory) / 'raw.xex', Path(directory) / 'final.xex'
                source.write_bytes(data)
                configure(source, output, dashboard_resource=metadata)
                actual = output.read_bytes()
                self.assertEqual(branding.resource_from_xex(actual), self.spa)
                self.assertEqual(actual[0x264:0x278], digest(actual, 0x100, 0x400))
                self.assertEqual(actual[0x400:], data[0x400:])
                if existing:
                    self.assertIn(b'OTHERRES', actual[:0x100])
                output.unlink()
                metadata['sha256'] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'differs from the linked'):
                    configure(source, output, dashboard_resource=metadata)
                self.assertFalse(output.exists())
