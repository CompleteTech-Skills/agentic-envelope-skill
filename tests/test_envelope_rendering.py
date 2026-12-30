"""Synthetic unit tests for printable envelope rendering and optional logo fallback."""

from __future__ import annotations

import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import cast
from unittest import mock

from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas as pdf_canvas

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import generate_envelope as env  # noqa: E402


def _synthetic_png() -> bytes:
    """Return a minimal valid 1x1 RGB PNG image created in memory."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x20\x40\x80")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _synthetic_context(**overrides: dict[str, str]) -> dict[str, dict[str, str]]:
    """Build a synthetic envelope context with no real sender/recipient data."""
    context: dict[str, dict[str, str]] = {
        "provider": {
            "legal_name": "Example Sender LLC",
            "trade_name": "Example Sender",
            "address_line1": "100 Sender Plaza",
            "address_line2": "Suite 200",
            "city": "Albany",
            "state": "NY",
            "postal_code": "12207",
            "country": "USA",
        },
        "client": {
            "legal_name": "Synthetic Recipient Corp.",
            "trade_name": "Synthetic Recipient",
            "address_line1": "200 Demo Avenue",
            "address_line2": "Floor 5",
            "city": "Buffalo",
            "state": "NY",
            "postal_code": "14202",
            "country": "USA",
        },
        "branding": {
            "logo_path": "",
            "logo_monogram": "ES",
            "brand_name": "Example Sender",
            "brand_tagline": "Synthetic testing tagline",
            "accent_color": "#1E3A8A",
            "accent_color_dark": "#0F172A",
            "accent_color_soft": "#EEF2FF",
            "muted_color": "#64748B",
            "border_color": "#E2E8F0",
            "watermark_enabled": "no",
            "watermark_text": "DEMO DRAFT",
        },
        "envelope": {
            "recipient_attention": "Attn: Operations Desk",
            "postage_box_text": "STAMP HERE",
            "include_return_address": "yes",
            "footer_note": "#10 envelope layout - print at 100% scale - demonstration addressing only",
        },
    }
    for section, updates in overrides.items():
        context[section].update(updates)
    return context


class RecordingCanvas:
    """Minimal canvas double recording geometry, text, image, and page operations."""

    def __init__(self, filename: str, pagesize: tuple[float, float] = (0.0, 0.0)) -> None:
        self.filename = filename
        self.pagesize = pagesize
        self.title: str | None = None
        self.author: str | None = None
        self.fill_colors: list[object] = []
        self.drawn_strings: list[tuple[float, float, str]] = []
        self.centred_strings: list[tuple[float, float, str]] = []
        self.images: list[tuple[object, float, float, float | None, float | None]] = []
        self.round_rects: list[tuple[float, float, float, float, float]] = []
        self.pages = 0
        self.saved = False

    def setTitle(self, title: str) -> None:
        self.title = title

    def setAuthor(self, author: str) -> None:
        self.author = author

    def saveState(self) -> None:
        pass

    def restoreState(self) -> None:
        pass

    def translate(self, x: float, y: float) -> None:
        pass

    def rotate(self, angle: float) -> None:
        pass

    def setStrokeColor(self, color: object) -> None:
        pass

    def setFillColor(self, color: object) -> None:
        self.fill_colors.append(color)

    def setLineWidth(self, width: float) -> None:
        pass

    def setFont(self, name: str, size: float) -> None:
        pass

    def rect(self, x: float, y: float, w: float, h: float, stroke: int = 1, fill: int = 0) -> None:
        pass

    def roundRect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        radius: float,
        stroke: int = 1,
        fill: int = 0,
    ) -> None:
        self.round_rects.append((x, y, w, h, radius))

    def drawString(self, x: float, y: float, text: str) -> None:
        self.drawn_strings.append((x, y, text))

    def drawCentredString(self, x: float, y: float, text: str) -> None:
        self.centred_strings.append((x, y, text))

    def drawImage(
        self,
        image: object,
        x: float,
        y: float,
        width: float | None = None,
        height: float | None = None,
        preserveAspectRatio: bool = False,
        mask: object = None,
    ) -> None:
        self.images.append((image, x, y, width, height))

    def showPage(self) -> None:
        self.pages += 1

    def save(self) -> None:
        self.saved = True

    def recipient_lines(self) -> list[str]:
        """Return text drawn in the recipient block column ordered top to bottom."""
        entries = [(y, text) for x, y, text in self.drawn_strings if x > 3.0 * inch]
        entries.sort(key=lambda item: item[0], reverse=True)
        return [text for _, text in entries]

    def all_text(self) -> list[str]:
        return [text for _, _, text in self.drawn_strings] + [text for _, _, text in self.centred_strings]


class EnvelopeRenderingTests(unittest.TestCase):
    def _render_with_recording_canvas(self, context: dict[str, dict[str, str]]) -> RecordingCanvas:
        captured: list[RecordingCanvas] = []

        def factory(filename: str, pagesize: tuple[float, float]) -> RecordingCanvas:
            rec = RecordingCanvas(filename, pagesize=pagesize)
            captured.append(rec)
            return rec

        with mock.patch.object(env.pdf_canvas, "Canvas", side_effect=factory):
            env.build_envelope_pdf(context, Path("ignored_synthetic_envelope.pdf"))
        self.assertEqual(len(captured), 1)
        return captured[0]

    def test_page_size_single_page_recipient_order_postage_and_footer(self) -> None:
        context = _synthetic_context()
        rec = self._render_with_recording_canvas(context)

        self.assertEqual(rec.pages, 1)
        self.assertTrue(rec.saved)
        self.assertAlmostEqual(rec.pagesize[0], 9.5 * inch)
        self.assertAlmostEqual(rec.pagesize[1], 4.125 * inch)

        self.assertEqual(
            rec.recipient_lines(),
            [
                "Attn: Operations Desk",
                "Synthetic Recipient",
                "200 Demo Avenue",
                "Floor 5",
                "Buffalo, NY 14202",
                "USA",
            ],
        )

        centred_texts = [text for _, _, text in rec.centred_strings]
        self.assertIn("STAMP HERE", centred_texts)
        self.assertTrue(any("print at 100% scale" in text for text in centred_texts))

    def test_optional_attention_and_address_line2_omitted_when_blank(self) -> None:
        context = _synthetic_context(
            client={"address_line2": ""},
            envelope={"recipient_attention": "   "},
        )
        rec = self._render_with_recording_canvas(context)

        self.assertEqual(
            rec.recipient_lines(),
            [
                "Synthetic Recipient",
                "200 Demo Avenue",
                "Buffalo, NY 14202",
                "USA",
            ],
        )

    def test_disabling_return_address_removes_sender_lines_only(self) -> None:
        context = _synthetic_context(envelope={"include_return_address": "no"})
        rec = self._render_with_recording_canvas(context)

        all_text = rec.all_text()
        self.assertIn("Example Sender", all_text)
        self.assertIn("Synthetic testing tagline", all_text)
        self.assertEqual(
            rec.recipient_lines(),
            [
                "Attn: Operations Desk",
                "Synthetic Recipient",
                "200 Demo Avenue",
                "Floor 5",
                "Buffalo, NY 14202",
                "USA",
            ],
        )
        for sender_line in ("100 Sender Plaza", "Suite 200", "Albany, NY 12207"):
            self.assertNotIn(sender_line, all_text)

    def test_local_image_branch_uses_synthetic_png_without_monogram(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo_file = Path(tmp) / "synthetic_logo.png"
            logo_file.write_bytes(_synthetic_png())

            rec = RecordingCanvas("ignored.pdf")
            pal = env.palette(_synthetic_context()["branding"])
            env.draw_logo_badge(
                cast(pdf_canvas.Canvas, rec),
                10,
                20,
                36,
                {"logo_path": str(logo_file), "logo_monogram": "XY"},
                pal,
            )

            self.assertEqual(len(rec.images), 1)
            self.assertEqual(rec.centred_strings, [])

    def test_monogram_branch_for_absent_blank_and_unreadable_logo_inputs(self) -> None:
        pal = env.palette(_synthetic_context()["branding"])
        with tempfile.TemporaryDirectory() as tmp:
            unreadable = Path(tmp) / "corrupt_logo.png"
            unreadable.write_bytes(b"not a valid image payload")
            missing = Path(tmp) / "does_not_exist.png"

            cases = [
                ("absent", {}),
                ("blank", {"logo_path": "   "}),
                ("missing", {"logo_path": str(missing)}),
                ("unreadable", {"logo_path": str(unreadable)}),
            ]
            for label, extra in cases:
                with self.subTest(case=label):
                    rec = RecordingCanvas("ignored.pdf")
                    branding = {"logo_monogram": "AB", **extra}
                    env.draw_logo_badge(cast(pdf_canvas.Canvas, rec), 10, 20, 36, branding, pal)
                    self.assertEqual(rec.images, [])
                    self.assertIn("AB", [text for _, _, text in rec.centred_strings])

    def test_configured_and_default_initials(self) -> None:
        pal = env.palette({})
        cases = [
            ("configured", {"logo_monogram": "QRS"}, "QRS"),
            ("trimmed", {"logo_monogram": " WXYZ "}, "WXY"),
            ("missing_default", {}, "CT"),
            ("blank_default", {"logo_monogram": "   "}, "CT"),
        ]
        for label, branding, expected in cases:
            with self.subTest(case=label):
                rec = RecordingCanvas("ignored.pdf")
                env.draw_logo_badge(cast(pdf_canvas.Canvas, rec), 0, 0, 36, branding, pal)
                self.assertIn(expected, [text for _, _, text in rec.centred_strings])

    def test_palette_fallback_for_invalid_hex_colors(self) -> None:
        pal = env.palette(
            {
                "accent_color": "not-a-hex",
                "accent_color_dark": "",
                "accent_color_soft": "#ZZZ",
                "muted_color": "invalid",
                "border_color": "not-hex",
            }
        )
        self.assertEqual(pal["accent"], colors.HexColor("#1E3A8A"))
        self.assertEqual(pal["accent_dark"], colors.HexColor("#0F172A"))
        self.assertEqual(pal["accent_soft"], colors.HexColor("#EEF2FF"))
        self.assertEqual(pal["muted"], colors.HexColor("#64748B"))
        self.assertEqual(pal["border"], colors.HexColor("#E2E8F0"))
        self.assertEqual(pal["ink"], colors.HexColor("#0F172A"))
        self.assertEqual(pal["white"], colors.white)

    def test_real_render_without_binary_assets_produces_single_10_envelope_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_logo = Path(tmp) / "no_logo_asset.png"
            out_pdf = Path(tmp) / "text_only_envelope.pdf"
            context = _synthetic_context(
                branding={"logo_path": str(missing_logo), "logo_monogram": "TO"},
                envelope={"include_return_address": "yes"},
            )

            env.build_envelope_pdf(context, out_pdf)

            self.assertTrue(out_pdf.exists())
            data = out_pdf.read_bytes()
            self.assertGreater(len(data), 0)
            self.assertTrue(data.startswith(b"%PDF-"))
            self.assertIn(b"%%EOF", data[-64:])

            # Confirm one page with #10 envelope MediaBox (9.5 x 4.125 in = 684 x 297 pt)
            page_matches = re.findall(rb"/Type\s*/Page\b", data)
            self.assertEqual(len(page_matches), 1)
            mediabox = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]", data)
            self.assertIsNotNone(mediabox)
            assert mediabox is not None
            self.assertAlmostEqual(float(mediabox.group(1)), 9.5 * 72, places=2)
            self.assertAlmostEqual(float(mediabox.group(2)), 4.125 * 72, places=2)


if __name__ == "__main__":
    unittest.main()
