from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from delivery.package import ROOT, check_archive, count_files, inputs, package, sources


class ArchiveTests(unittest.TestCase):
    def test_input_manifest_contains_every_package_source(self):
        names = set(sources(ROOT))
        self.assertIn("tactics/__main__.py", names)
        self.assertIn("netframe/wire.py", names)
        self.assertIn("delivery/package.py", names)
        self.assertTrue(all(name.endswith(".py") for name in names))

    def test_generated_runtime_state_omitted(self):
        names = [name for name, data in inputs(ROOT)]
        self.assertIn(".gitignore", names)
        self.assertNotIn(".duskrelay/league.sqlite", names)
        self.assertFalse(any("__pycache__" in name for name in names))

    def test_counter_uses_python_files_only(self):
        entries = [("file.py", b"# comment\n\nx = 2\n"), ("README.md", b"text\n")]
        count = count_files(entries)
        self.assertEqual(count.files, 1)
        self.assertEqual(count.raw_lines, 3)
        self.assertEqual(count.code_lines, 1)

    def test_packaging_is_deterministic(self):
        with TemporaryDirectory() as directory:
            one = Path(directory) / "one.zip"
            two = Path(directory) / "two.zip"
            first = package(ROOT, one)
            second = package(ROOT, two)
            self.assertEqual(first, second)
            self.assertEqual(one.read_bytes(), two.read_bytes())
            with ZipFile(one) as archive:
                names = archive.namelist()
                self.assertTrue(all(n.startswith("duskrelay/") for n in names))
                self.assertIn("duskrelay/.gitignore", names)
                self.assertIsNone(archive.testzip())

    def test_disallow_unexpected_archive_files(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "unexpected.zip"
            with ZipFile(target, "w") as archive:
                archive.writestr("duskrelay/.git/config", b"[core]")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                check_archive(target)

    def test_reject_traversal(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "bad.zip"
            with ZipFile(target, "w") as archive:
                archive.writestr("duskrelay/../outside.py", b"")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                check_archive(target)
