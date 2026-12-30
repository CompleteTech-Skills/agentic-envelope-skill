"""Exercise the documented envelope workflow from a text-only bundle."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import validate_quality


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "generate_envelope.py",
    "config.ini",
    "examples/client_address_override.ini",
)


class TextBundleWorkflowTests(unittest.TestCase):
    def test_documented_override_workflow_runs_without_binary_logo(self) -> None:
        candidates = {
            path.relative_to(ROOT).as_posix(): path
            for path in validate_quality.publish_candidate_files(validate_quality.ignore_patterns())
        }
        missing = [relative for relative in REQUIRED_FILES if relative not in candidates]
        self.assertFalse(
            missing,
            "text-only install cannot run the documented workflow; missing publish candidates: "
            + ", ".join(missing),
        )

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "install"
            stage.mkdir()
            for relative in REQUIRED_FILES:
                destination = stage / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(candidates[relative], destination)

            output = Path(tmp) / "generated" / "envelope.pdf"
            result = subprocess.run(
                [
                    sys.executable,
                    "generate_envelope.py",
                    "--config",
                    "config.ini",
                    "examples/client_address_override.ini",
                    "--out",
                    str(output),
                ],
                cwd=stage,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(output.is_file(), "generator did not create the requested PDF")
            self.assertGreater(output.stat().st_size, 0, "generated PDF is empty")
            self.assertFalse((stage / "assets" / "logo.png").exists())

    def test_missing_required_override_fails_without_creating_pdf(self) -> None:
        candidates = {
            path.relative_to(ROOT).as_posix(): path
            for path in validate_quality.publish_candidate_files(validate_quality.ignore_patterns())
        }
        missing = [relative for relative in REQUIRED_FILES if relative not in candidates]
        self.assertFalse(
            missing,
            "text-only install cannot run the documented workflow; missing publish candidates: "
            + ", ".join(missing),
        )

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "install"
            stage.mkdir()
            for relative in REQUIRED_FILES:
                destination = stage / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(candidates[relative], destination)

            output = Path(tmp) / "generated" / "should-not-exist.pdf"
            result = subprocess.run(
                [
                    sys.executable,
                    "generate_envelope.py",
                    "--config",
                    "config.ini",
                    "examples/missing_required_override.ini",
                    "--out",
                    str(output),
                ],
                cwd=stage,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("Missing config file", result.stderr)
            self.assertFalse(output.exists(), "failed generation must not create a PDF")


if __name__ == "__main__":
    unittest.main()
