from __future__ import annotations

import configparser
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
NORTHWIND_INI = REPO_ROOT / "examples" / "northwind_address.ini"
EXAMPLE_MD = REPO_ROOT / "assets" / "examples" / "example.md"
EXAMPLE_DOCX = REPO_ROOT / "assets" / "examples" / "example.docx"

WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def normalize_text(value: str) -> str:
    """Normalize punctuation and whitespace while preserving words and numbers."""
    collapsed = re.sub(r"[^\w\s]", " ", value)
    return " ".join(collapsed.lower().split())


def load_expected_recipient(ini_path: Path) -> dict[str, str]:
    parser = configparser.ConfigParser(interpolation=None)
    read_files = parser.read(ini_path, encoding="utf-8")
    if not read_files:
        raise FileNotFoundError(f"Could not read configuration file: {ini_path}")

    attention = parser.get("envelope", "recipient_attention").strip()
    attention = re.sub(r"^attn:\s*", "", attention, flags=re.IGNORECASE)

    address_parts = [
        parser.get("client", "address_line1").strip(),
        parser.get("client", "address_line2").strip(),
        parser.get("client", "city").strip(),
        parser.get("client", "state").strip(),
        parser.get("client", "postal_code").strip(),
    ]
    address = ", ".join(part for part in address_parts if part)

    return {
        "recipient": attention,
        "organization": parser.get("client", "legal_name").strip(),
        "address": address,
    }


def extract_docx_paragraphs_from_xml(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    for paragraph in root.findall(".//w:body/w:p", WORD_NS):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", WORD_NS))
        paragraphs.append(text)
    return paragraphs


def extract_docx_paragraphs(docx_path: Path) -> list[str]:
    with zipfile.ZipFile(docx_path) as archive:
        return extract_docx_paragraphs_from_xml(archive.read("word/document.xml"))


def extract_recipient_fields(lines: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    pattern = re.compile(r"^\s*[-•*]\s*(Recipient|Organization|Address):\s*(.+?)\s*$")
    for line in lines:
        match = pattern.match(line)
        if match:
            fields[match.group(1).lower()] = match.group(2)
    return fields


def recipient_matches(expected: dict[str, str], actual: dict[str, str]) -> bool:
    for key in ("recipient", "organization", "address"):
        if key not in actual:
            return False
        if normalize_text(expected[key]) != normalize_text(actual[key]):
            return False
    return True


class ExampleManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.expected = load_expected_recipient(NORTHWIND_INI)

    def assert_recipient_matches(self, source: str, lines: list[str]) -> None:
        actual = extract_recipient_fields(lines)
        for key in ("recipient", "organization", "address"):
            self.assertIn(key, actual, f"{source} is missing {key!r}")
            self.assertEqual(
                normalize_text(self.expected[key]),
                normalize_text(actual[key]),
                f"{source} {key} mismatch: expected {self.expected[key]!r}, got {actual[key]!r}",
            )

    def test_markdown_manifest_matches_northwind_ini(self) -> None:
        lines = EXAMPLE_MD.read_text(encoding="utf-8").splitlines()
        self.assert_recipient_matches("assets/examples/example.md", lines)

    def test_docx_manifest_matches_northwind_ini(self) -> None:
        paragraphs = extract_docx_paragraphs(EXAMPLE_DOCX)
        self.assert_recipient_matches("assets/examples/example.docx", paragraphs)

    def test_docx_extraction_joins_split_runs(self) -> None:
        xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            b"<w:body><w:p>"
            b'<w:r><w:t xml:space="preserve">\xe2\x80\xa2 Address: 240 Harbor Point </w:t></w:r>'
            b"<w:r><w:t>Blvd, Suite 700</w:t></w:r>"
            b'<w:r><w:t xml:space="preserve">, Seattle, WA 98121</w:t></w:r>'
            b"</w:p></w:body></w:document>"
        )
        self.assertEqual(
            extract_docx_paragraphs_from_xml(xml),
            ["• Address: 240 Harbor Point Blvd, Suite 700, Seattle, WA 98121"],
        )

    def test_comparison_allows_punctuation_and_spacing_differences(self) -> None:
        actual = {
            "recipient": "Morgan Reyes  General Counsel.",
            "organization": "Northwind Trading Co",
            "address": "240 Harbor Point Blvd.,   Suite 700   Seattle WA  98121",
        }
        self.assertTrue(recipient_matches(self.expected, actual))

    def test_stale_suite_fails_comparison(self) -> None:
        actual = dict(self.expected, address="240 Harbor Point Blvd, Suite 800, Seattle, WA 98121")
        self.assertFalse(recipient_matches(self.expected, actual))

    def test_stale_postal_code_fails_comparison(self) -> None:
        actual = dict(self.expected, address="240 Harbor Point Blvd, Suite 700, Seattle, WA 15222")
        self.assertFalse(recipient_matches(self.expected, actual))


if __name__ == "__main__":
    unittest.main()
