"""Synthetic ClawHub bundle exclusion checks using temporary files only."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("quality", ROOT / "scripts/validate_quality.py")
assert SPEC and SPEC.loader
quality = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quality)

PRIVATE_PATTERNS = (".env", ".env.*", "secrets.json", "*secret*.json", "*_secret.ini", "*_local.ini")


class BundleExclusionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "bundle"
        self.root.mkdir()

    def write(self, relative, content=b"synthetic fixture\n"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def add_bundle_files(self):
        # Invalid bytes prove that selection does not parse private contents.
        self.write("nested/private/.env.local", b"\xff\xfePRIVATE")
        self.write("nested/private/customer_secret.json", b"\xff\xfePRIVATE")
        self.write("nested/private/customer_secret.ini", b"\xff\xfePRIVATE")
        self.write("nested/private/workstation_local.ini", b"\xff\xfePRIVATE")
        self.write("assets/logo.png", b"synthetic logo bytes")
        self.write("output/generated.pdf", b"synthetic PDF bytes")
        self.write("config.ini", b"[settings]\nmode = demo\n")
        self.write("examples/sample.ini", b"[example]\nvalue = safe\n")
        self.write("scripts/validate_quality.py", b"synthetic validator\n")

    def assert_selection(self, patterns, checkout=False):
        selected = {path.relative_to(self.root).as_posix() for path in quality.publish_candidate_files(patterns)}
        expected = {"config.ini", "examples/sample.ini"}
        if checkout:
            expected.add(".clawhubignore")
        self.assertEqual(selected, expected)

    def test_checkout_ignore_patterns_exclude_nested_private_and_generated_files(self):
        self.add_bundle_files()
        self.write(".clawhubignore", ("\n".join(quality.DEFAULT_CLAWHUBIGNORE_PATTERNS) + "\n").encode())
        (self.root / ".git").mkdir()

        with patch.object(quality, "ROOT", self.root):
            patterns = quality.ignore_patterns()
            self.assert_selection(patterns, checkout=True)
            for pattern in PRIVATE_PATTERNS:
                self.assertIn(pattern, patterns)

    def test_installed_bundle_uses_aligned_fallback_patterns(self):
        self.add_bundle_files()
        with patch.object(quality, "ROOT", self.root):
            patterns = quality.ignore_patterns()
            self.assert_selection(patterns)
            for pattern in PRIVATE_PATTERNS:
                self.assertIn(pattern, patterns)
            self.assertIn("scripts/validate_quality.py", patterns)

    def test_missing_ignore_is_an_error_only_in_checkout(self):
        (self.root / ".git").mkdir()
        with patch.object(quality, "ROOT", self.root), self.assertRaisesRegex(RuntimeError, r"\.clawhubignore"):
            quality.ignore_patterns()

    def test_missing_required_private_pattern_is_rejected(self):
        for required_pattern in PRIVATE_PATTERNS:
            with self.subTest(pattern=required_pattern):
                patterns = list(quality.DEFAULT_CLAWHUBIGNORE_PATTERNS)
                patterns.remove(required_pattern)
                with self.assertRaisesRegex(RuntimeError, "missing required pattern"):
                    quality.validate_ignore_patterns(patterns)


if __name__ == "__main__":
    unittest.main()
