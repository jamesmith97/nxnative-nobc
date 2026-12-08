"""Identity of a RomFS image (dm/tools/romfs_image.py identity, dm/host/romfs_identity.h): the line's format, Python and C agreeing on it, and the check main.m makes at start
(match, another version, missing, cut off, unreadable identity, no identity). Synthetic images only."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('romfs_image', REPO / 'dm/tools/romfs_image.py')
assert spec is not None and spec.loader is not None
image = importlib.util.module_from_spec(spec); spec.loader.exec_module(image)

CHECK_C = r'''#include "romfs_identity.h"
int main(int argc, char **argv) {
    romfs_id want, got; char line[400], msg[900];
    if (argc == 3 && !strcmp(argv[1], "of")) {   /* of IMAGE: the identity line the C reader computes */
        if (!romfs_id_of_image(argv[2], &got)) return 1;
        romfs_id_text(&got, line, sizeof line); puts(line); return 0;
    }
    if (argc != 4 || strcmp(argv[1], "check")) return 2;   /* check EXPECTED IMAGE: exit code = verdict, then the message */
    int rc = romfs_id_check(argv[2], argv[3], &want, &got);
    if (rc != ROMFS_ID_OK && rc != ROMFS_ID_NONE) { romfs_id_message(rc, &want, &got, "org.example.game", msg, sizeof msg); puts(msg); }
    return rc;
}
'''


class Identity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tools.cleanup)
        root = Path(cls.tools.name); (root / 'check.c').write_text(CHECK_C); cls.check = root / 'check'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I', str(REPO / 'dm/host'), str(root / 'check.c'), '-o', str(cls.check)], check=True)
        cls.data = root / 'data'
        for name, size in (('wanted', 70_000), ('other', 70_001)):   # a first index chunk bigger than nothing, a second not a multiple of 8
            d = root / name; (d / 'sub').mkdir(parents=True)
            (d / 'marker').write_text(name); (d / 'sub' / 'big').write_bytes(bytes(range(256)) * (size // 256) + b'x' * (size % 256))
            image.pack(d, root / f'{name}.img')
        cls.wanted, cls.other = root / 'wanted.img', root / 'other.img'

    def test_line_format_and_parse(self):
        line = image.identity(self.wanted, 'ABC', '1.2.1 beta', 'v327680')
        fields = image.parse_identity(line)
        self.assertEqual((fields['title'], fields['version'], fields['build']), ('ABC', '1.2.1_beta', 'v327680'))
        self.assertEqual(fields['size'], self.wanted.stat().st_size); self.assertRegex(fields['index'], r'^[0-9a-f]{16}$')
        self.assertTrue(line.startswith('DMROMFSID1 title=')); self.assertNotIn('\n', line)
        with self.assertRaises(ValueError): image.parse_identity('something else')
        with self.assertRaises(ValueError): image.parse_identity('DMROMFSID1 title=x')
        valid = 'DMROMFSID1 title=T version=1 build=b size=64 index=0123456789abcdef'
        self.assertEqual(image.parse_identity(valid + '\n')['size'], 64)
        malformed = (
            valid + ' size=64',                         # duplicate field
            valid.replace('index=', 'extra=x index='), # unknown field
            valid.replace('size=64', 'size=+64'),       # non-decimal size
            valid.replace('size=64', 'size=0'),         # impossible image size
            valid.replace('index=0123456789abcdef', 'index=0123456789ABCDEf'), # uppercase hex
            valid.replace('index=0123456789abcdef', 'index=1234'), # short hash
            valid.replace('title=T ', ''),              # missing metadata field
            valid.replace('  ', ' '),
            valid + '\nextra',
            valid + '\r\n',
            valid.replace(' ', '\t', 1),
        )
        for bad in malformed:
            with self.subTest(identity=bad), self.assertRaises(ValueError):
                image.parse_identity(bad)

    def test_same_image_same_identity_other_image_other_identity(self):
        a, b = image.identity(self.wanted, 'A', '1', 'x'), image.identity(self.wanted, 'B', '2', 'y')
        self.assertTrue(image.same_identity(a, b))   # title, version and build only describe the image
        self.assertFalse(image.same_identity(a, image.identity(self.other)))

    def test_python_and_c_compute_the_same_identity(self):
        for img in (self.wanted, self.other):
            c = subprocess.run([str(self.check), 'of', str(img)], capture_output=True, text=True, check=True).stdout.strip()
            self.assertTrue(image.same_identity(c, image.identity(img)), c)

    def test_header_bytes_are_part_of_the_identity(self):
        # Keep the image length and index unchanged while changing only the header's entry count.
        # Both implementations must include all 32 header bytes in the FNV-1a identity.
        import struct
        with tempfile.TemporaryDirectory() as t:
            changed = Path(t) / 'header-changed.img'
            data = bytearray(self.wanted.read_bytes())
            count = struct.unpack_from('<Q', data, 24)[0]
            struct.pack_into('<Q', data, 24, count + 1)
            changed.write_bytes(data)
            python_identity = image.identity(changed)
            c_identity = subprocess.run(
                [str(self.check), 'of', str(changed)],
                capture_output=True, text=True, check=True
            ).stdout.strip()
            self.assertTrue(image.same_identity(c_identity, python_identity), c_identity)
            self.assertFalse(image.same_identity(image.identity(self.wanted), python_identity))

    def test_identity_file_is_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'romfs.id'
            r = subprocess.run(['python3', '-I', str(REPO / 'dm/tools/romfs_image.py'), '--identity', str(self.wanted), 'T', '1.0', 'v0'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr); f.write_text(r.stdout)
            self.assertEqual(r.stdout.count('\n'), 1)
            self.assertEqual(subprocess.run([str(self.check), 'check', str(f), str(self.wanted)]).returncode, 0)   # ROMFS_ID_OK
            bad = subprocess.run(['python3', '-I', str(REPO / 'dm/tools/romfs_image.py'), '--identity', str(Path(t) / 'missing.img')], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0); self.assertIn('[RED]', bad.stderr)

    def test_verdicts(self):
        OK, NONE, BAD, MISSING, UNREADABLE, DIFFERENT = range(6)
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); ident = t / 'romfs.id'; ident.write_text(image.identity(self.wanted, 'T', '1.0', 'v0') + '\n')
            def check(expected, img):
                r = subprocess.run([str(self.check), 'check', str(expected), str(img)], capture_output=True, text=True); return r.returncode, r.stdout
            self.assertEqual(check(ident, self.wanted)[0], OK)
            rc, msg = check(ident, self.other)
            self.assertEqual(rc, DIFFERENT)
            for text in (
                'ไฟล์ภาพเกมบนอุปกรณ์นี้เป็นของเกมคนละเวอร์ชัน',
                'คาดว่าต้องใช้: T 1.0 (build v0, %d bytes' % self.wanted.stat().st_size,
                'พบไฟล์: %d ไบต์' % self.other.stat().st_size,
                'scripts/push_romfs.sh <device UDID> org.example.game <RomFS.img>',
            ):
                self.assertIn(text, msg)
            rc, msg = check(ident, t / 'none.img')
            self.assertEqual(rc, MISSING)
            self.assertIn('ไม่พบไฟล์ภาพเกมบนอุปกรณ์นี้', msg)
            cut = t / 'cut.img'; cut.write_bytes(self.wanted.read_bytes()[:-5000])
            self.assertEqual(check(ident, cut)[0], UNREADABLE)
            junk = t / 'junk.id'; junk.write_text('DMROMFSID1 title=T\n'); self.assertEqual(check(junk, self.wanted)[0], BAD)
            junk.write_text('hello'); self.assertEqual(check(junk, self.wanted)[0], BAD)
            good = image.identity(self.wanted)
            junk.write_text(good + '\nextra\n'); self.assertEqual(check(junk, self.wanted)[0], BAD)
            junk.write_text(good); self.assertEqual(check(junk, self.wanted)[0], BAD)
            for malformed in (
                good + ' size=1',
                good.replace('index=', 'unknown=x index='),
                good.replace('size=', 'size=+'),
                good.replace('index=', 'index=ABC'),
                good.replace('title=', 'title=oversized-metadata-value-that-exceeds-the-fixed-buffer-'),
            ):
                junk.write_text(malformed + '\n')
                with self.subTest(identity=malformed):
                    self.assertEqual(check(junk, self.wanted)[0], BAD)
            self.assertEqual(check(t / 'absent.id', self.wanted)[0], NONE)   # a build without an identity takes any image


    def test_romfs_source_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / 'root'; root.mkdir()
            outside = Path(t) / 'outside'; outside.write_text('not part of RomFS')
            (root / 'file-link').symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                image.entries(root)
            (root / 'file-link').unlink()
            (root / 'dir-link').symlink_to(Path(t), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                image.entries(root)
            root_link = Path(t) / 'root-link'
            root_link.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                image.entries(root_link)

    def test_failed_romfs_write_preserves_previous_image_and_cleans_part_files(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / 'root'; root.mkdir()
            (root / 'file').write_bytes(b'original')
            dst = Path(t) / 'romfs.img'
            image.pack(root, dst)
            before = dst.read_bytes()
            (root / 'file').write_bytes(b'changed')
            with mock.patch.object(image, 'copy_file', side_effect=OSError('simulated write failure')):
                with self.assertRaisesRegex(OSError, 'simulated write failure'):
                    image.pack(root, dst)
            self.assertEqual(dst.read_bytes(), before)
            self.assertFalse(Path(str(dst) + '.part').exists())
            self.assertFalse(Path(str(dst) + '.inputs.json.part').exists())
            self.assertTrue(Path(str(dst) + '.inputs.json').is_file())


    def test_romfs_source_rejects_fifo_special_files(self):
        import os
        if not hasattr(os, 'mkfifo'):
            self.skipTest('FIFO creation is unavailable on this platform')
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / 'root'
            root.mkdir()
            fifo = root / 'stream.fifo'
            try:
                os.mkfifo(fifo)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f'FIFO creation is unavailable: {exc}')
            with self.assertRaisesRegex(ValueError, 'non-regular file'):
                image.entries(root)
            dst = Path(t) / 'romfs.img'
            with self.assertRaisesRegex(ValueError, 'non-regular file'):
                image.pack(root, dst)
            self.assertFalse(dst.exists())


    def test_copy_file_rejects_fifo_without_blocking(self):
        import io
        import os
        if not hasattr(os, 'mkfifo'):
            self.skipTest('FIFO creation is unavailable on this platform')
        with tempfile.TemporaryDirectory() as t:
            fifo = Path(t) / 'stream.fifo'
            try:
                os.mkfifo(fifo)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f'FIFO creation is unavailable: {exc}')
            with self.assertRaisesRegex(ValueError, 'not a regular file'):
                image.copy_file(fifo, io.BytesIO())


if __name__ == '__main__':
    unittest.main()
