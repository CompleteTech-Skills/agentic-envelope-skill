"""Offline checks for this skill's discovery metadata and local references."""

import importlib.util
import json
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_REPOSITORY = "CompleteTech-Skills/agentic-envelope-skill"
CANONICAL_HOMEPAGE = f"https://github.com/{CANONICAL_REPOSITORY}"

SPEC = importlib.util.spec_from_file_location("quality", ROOT / "scripts/validate_quality.py")
assert SPEC and SPEC.loader
quality = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quality)


def read_frontmatter():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not match:
        raise AssertionError("SKILL.md frontmatter is missing")
    return yaml.safe_load(match.group(1))


class SkillMetadataTests(unittest.TestCase):
    def test_full_description_parses_as_one_yaml_scalar(self):
        frontmatter = read_frontmatter()
        description = frontmatter["description"]
        self.assertIsInstance(description, str)
        self.assertIn("#10", description)
        self.assertIn("envelope", description.lower())
        self.assertIn("delivery packaging", description.lower())

    def test_canonical_metadata(self):
        frontmatter = read_frontmatter()
        openclaw = frontmatter["metadata"]["openclaw"]
        manifest = json.loads((ROOT / "skill-package.json").read_text(encoding="utf-8"))

        self.assertEqual(frontmatter["name"], "agentic-envelope-skill")
        self.assertEqual(frontmatter["version"], "1.0.3")
        self.assertEqual(openclaw["skillKey"], frontmatter["name"])
        self.assertEqual(openclaw["homepage"], CANONICAL_HOMEPAGE)
        self.assertEqual(manifest["repository"], CANONICAL_REPOSITORY)

    def test_quality_validator_rejects_unrelated_homepage_paths(self):
        quality.validate_homepage(CANONICAL_HOMEPAGE)
        for homepage in (
            "https://github.com/CompleteTech-Skills/other-skill",
            "https://github.com/CompleteTech-Skills/agentic-envelope-skill/other",
            "https://github.com/CompleteTech-LLC/agentic-envelope-skill",
            "https://example.com/CompleteTech-Skills/agentic-envelope-skill",
        ):
            with self.subTest(homepage=homepage), self.assertRaises(RuntimeError):
                quality.validate_homepage(homepage)

    def test_manifest_example_inputs_exist(self):
        manifest = json.loads((ROOT / "skill-package.json").read_text(encoding="utf-8"))
        for relative_path in manifest["example_inputs"]:
            with self.subTest(path=relative_path):
                path = (ROOT / relative_path).resolve()
                self.assertTrue(path.is_relative_to(ROOT.resolve()))
                self.assertTrue(path.is_file())

        for relative_path in (
            "generate_envelope.py",
            "config.ini",
            "examples/client_address_override.ini",
            "examples/northwind_address.ini",
            "assets/logo.png",
        ):
            with self.subTest(path=relative_path):
                self.assertTrue((ROOT / relative_path).is_file())


if __name__ == "__main__":
    unittest.main()
