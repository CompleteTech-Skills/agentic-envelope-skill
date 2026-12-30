# Quality Checks

Run the production-readiness checks from this repository root:

```bash
python3 scripts/validate_quality.py
```

The validator compiles Python files, runs Ruff, parses YAML/JSON/INI files, renders Mermaid sources when Mermaid tooling is available, runs generator `--help` smoke checks where generator scripts exist, runs catalog `--list` smoke checks where renderer catalog scripts exist, and runs Pyright when a `pyrightconfig.json` file is present.

GitHub Actions runs the same validator on push and pull request.

## Envelope CLI Tests

With the existing `reportlab` dependency from `requirements.txt` installed, run the offline generator CLI tests separately from the standard-library package checks:

```bash
python3 -m unittest discover -s tests -p 'test_envelope_*.py' -v
```

These tests use temporary synthetic INI files and an isolated copy of the generator to verify config override order, literal percent handling, CLI precedence without rewriting inputs, default and nested custom output handling, failure without PDF writes, and running outside the script directory with bundled relative inputs.
