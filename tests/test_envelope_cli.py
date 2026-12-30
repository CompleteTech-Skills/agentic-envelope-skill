"""Offline CLI and configuration boundary tests for generate_envelope.py."""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import generate_envelope  # noqa: E402

BASE_INI = """\
[provider]
legal_name = Base Sender LLC
trade_name = Base Sender
address_line1 = 100 Origin Way
address_line2 = Suite 10
city = Albany
state = NY
postal_code = 12207
country = USA

[client]
legal_name = Base Recipient Corp.
trade_name = Base Recipient
address_line1 = 200 Destination Ave
address_line2 = Floor 2
city = Boston
state = MA
postal_code = 02108
country = USA

[branding]
logo_path = assets/logo.png
logo_monogram = BS
brand_name = Base Sender
brand_tagline = Synthetic 100% offline proof
accent_color = #1E3A8A
watermark_enabled = no
watermark_text = DRAFT

[envelope]
recipient_attention = Attn: Base Office
postage_box_text = BASE POSTAGE
include_return_address = yes
footer_note = Print at 100% scale - synthetic fixture
"""

OVERRIDE_INI = """\
[provider]
address_line1 = 300 Override Blvd

[client]
trade_name = Override Recipient
address_line2 = Unit 50%

[envelope]
recipient_attention = Attn: 100% Override Desk
"""


def copy_isolated_skill(destination: Path) -> Path:
    """Copy the generator script and its bundled relative assets into destination."""
    shutil.copy2(REPO_ROOT / "generate_envelope.py", destination / "generate_envelope.py")
    shutil.copy2(REPO_ROOT / "config.ini", destination / "config.ini")
    (destination / "examples").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        REPO_ROOT / "examples" / "northwind_address.ini",
        destination / "examples" / "northwind_address.ini",
    )
    (destination / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "assets" / "logo.png", destination / "assets" / "logo.png")
    return destination / "generate_envelope.py"


def parse_reported_path(stdout: str) -> Path:
    prefix = "Envelope PDF: "
    for line in stdout.splitlines():
        if line.startswith(prefix):
            return Path(line[len(prefix) :].strip())
    raise AssertionError(f"Expected '{prefix}<path>' in stdout, got: {stdout!r}")


class EnvelopeContextTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="envelope-cli-ctx-")
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def _run_main_capturing_context(self, argv: list[str]) -> tuple[int, Dict[str, Dict[str, str]], Path, str]:
        captured: dict[str, object] = {}

        def fake_render(context: Dict[str, Dict[str, str]], out_path: Path) -> None:
            captured["context"] = context
            captured["out_path"] = out_path

        stdout = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["generate_envelope.py", *argv]),
            mock.patch.object(generate_envelope, "build_envelope_pdf", side_effect=fake_render),
            contextlib.redirect_stdout(stdout),
        ):
            code = generate_envelope.main()

        context = captured["context"]
        out_path = captured["out_path"]
        assert isinstance(context, dict)
        assert isinstance(out_path, Path)
        return code, context, out_path, stdout.getvalue()

    def test_later_ini_overrides_only_supplied_fields_and_preserves_percent_signs(self) -> None:
        base_path = self.tmp / "base.ini"
        override_path = self.tmp / "override.ini"
        out_target = self.tmp / "captured" / "envelope.pdf"
        base_path.write_text(BASE_INI, encoding="utf-8")
        override_path.write_text(OVERRIDE_INI, encoding="utf-8")

        code, context, out_path, stdout = self._run_main_capturing_context(
            ["--config", str(base_path), str(override_path), "--out", str(out_target)]
        )

        self.assertEqual(code, 0)
        self.assertEqual(out_path, out_target.resolve())
        self.assertEqual(parse_reported_path(stdout), out_target.resolve())

        # Later INI overrides supplied provider/client/envelope fields.
        self.assertEqual(context["provider"]["address_line1"], "300 Override Blvd")
        self.assertEqual(context["client"]["trade_name"], "Override Recipient")
        self.assertEqual(context["client"]["address_line2"], "Unit 50%")
        self.assertEqual(context["envelope"]["recipient_attention"], "Attn: 100% Override Desk")

        # Unspecified fields remain from the earlier INI.
        self.assertEqual(context["provider"]["legal_name"], "Base Sender LLC")
        self.assertEqual(context["provider"]["city"], "Albany")
        self.assertEqual(context["client"]["legal_name"], "Base Recipient Corp.")
        self.assertEqual(context["client"]["city"], "Boston")
        self.assertEqual(context["envelope"]["postage_box_text"], "BASE POSTAGE")
        self.assertEqual(context["envelope"]["include_return_address"], "yes")

        # Literal percent signs survive without interpolation errors.
        self.assertEqual(context["branding"]["brand_tagline"], "Synthetic 100% offline proof")
        self.assertEqual(context["envelope"]["footer_note"], "Print at 100% scale - synthetic fixture")

    def test_cli_switches_take_precedence_without_rewriting_inputs(self) -> None:
        base_path = self.tmp / "base.ini"
        override_path = self.tmp / "override.ini"
        out_target = self.tmp / "captured" / "cli_override.pdf"
        base_path.write_text(BASE_INI, encoding="utf-8")
        override_path.write_text(OVERRIDE_INI, encoding="utf-8")

        base_before = base_path.read_bytes()
        override_before = override_path.read_bytes()

        code, context, out_path, stdout = self._run_main_capturing_context(
            [
                "--config",
                str(base_path),
                str(override_path),
                "--out",
                str(out_target),
                "--recipient-attention",
                "Attn: CLI % Priority",
                "--postage-box-text",
                "FIRST CLASS",
                "--no-return-address",
            ]
        )

        self.assertEqual(code, 0)
        self.assertEqual(out_path, out_target.resolve())
        self.assertEqual(parse_reported_path(stdout), out_target.resolve())
        self.assertEqual(context["envelope"]["recipient_attention"], "Attn: CLI % Priority")
        self.assertEqual(context["envelope"]["postage_box_text"], "FIRST CLASS")
        self.assertEqual(context["envelope"]["include_return_address"], "no")

        # Input INI files are untouched.
        self.assertEqual(base_path.read_bytes(), base_before)
        self.assertEqual(override_path.read_bytes(), override_before)

    def test_empty_attention_cli_switch_overrides_ini_value(self) -> None:
        base_path = self.tmp / "base.ini"
        out_target = self.tmp / "captured" / "empty_attention.pdf"
        base_path.write_text(BASE_INI, encoding="utf-8")

        code, context, _, _ = self._run_main_capturing_context(
            ["--config", str(base_path), "--out", str(out_target), "--recipient-attention", ""]
        )

        self.assertEqual(code, 0)
        self.assertEqual(context["envelope"]["recipient_attention"], "")


class EnvelopeEntryPointTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="envelope-cli-e2e-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app_dir = self.root / "app"
        self.app_dir.mkdir()
        self.script = copy_isolated_skill(self.app_dir)

    def test_default_output_creates_pdf_in_output_directory(self) -> None:
        result = subprocess.run(
            [sys.executable, str(self.script)],
            cwd=self.app_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        expected = (self.app_dir / "output" / "addressed_envelope.pdf").resolve()
        self.assertEqual(parse_reported_path(result.stdout), expected)
        self.assertTrue(expected.is_file())
        self.assertTrue(expected.read_bytes().startswith(b"%PDF-"))

    def test_nested_custom_destination_creates_parents_without_default_output(self) -> None:
        custom_out = self.root / "nested" / "deeper" / "envelope.pdf"
        result = subprocess.run(
            [sys.executable, str(self.script), "--out", str(custom_out)],
            cwd=self.app_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(parse_reported_path(result.stdout), custom_out.resolve())
        self.assertTrue(custom_out.is_file())
        self.assertTrue(custom_out.read_bytes().startswith(b"%PDF-"))
        self.assertFalse((self.app_dir / "output").exists())
        self.assertEqual(list(self.root.rglob("*.pdf")), [custom_out])

    def test_missing_override_fails_without_writing_any_pdf(self) -> None:
        missing_override = self.root / "does_not_exist.ini"
        failed_out = self.root / "should_not_exist" / "envelope.pdf"
        result = subprocess.run(
            [
                sys.executable,
                str(self.script),
                "--config",
                "config.ini",
                str(missing_override),
                "--out",
                str(failed_out),
            ],
            cwd=self.app_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing config file(s):", result.stderr)
        self.assertFalse(failed_out.exists())
        self.assertFalse(failed_out.parent.exists())
        self.assertFalse((self.app_dir / "output").exists())
        self.assertEqual(list(self.root.rglob("*.pdf")), [])

    def test_running_outside_script_directory_with_bundled_relative_inputs(self) -> None:
        outside_cwd = self.root / "outside"
        outside_cwd.mkdir()
        custom_rel_out = Path("generated") / "outside_envelope.pdf"

        result = subprocess.run(
            [
                sys.executable,
                str(self.script),
                "--config",
                "config.ini",
                "examples/northwind_address.ini",
                "--out",
                str(custom_rel_out),
            ],
            cwd=outside_cwd,
            capture_output=True,
            text=True,
            check=False,
        )

        expected = (outside_cwd / custom_rel_out).resolve()
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(parse_reported_path(result.stdout), expected)
        self.assertTrue(expected.is_file())
        self.assertTrue(expected.read_bytes().startswith(b"%PDF-"))
        self.assertFalse((self.app_dir / "output").exists())
        self.assertEqual(list(self.root.rglob("*.pdf")), [expected])


if __name__ == "__main__":
    unittest.main()
