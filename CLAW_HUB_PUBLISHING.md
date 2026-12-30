# ClawHub Publishing

This repository is prepared for ClawHub publishing as a text-based OpenClaw skill bundle.

## Included In ClawHub

The ClawHub bundle is intended to include text-based skill material only:

- `SKILL.md`, `README.md`, `QUALITY.md`, and this file
- `agents/openai.yaml`
- `pyproject.toml`
- `.github/workflows/quality.yml`
- runtime scripts and their text inputs, examples, and references
- `references/` text files, schemas, catalogs, and examples
- `examples/` text inputs such as `.ini` files or README placeholders
- `assets/diagrams/*.mmd`
- config examples and templates where they are text-based

## Excluded From ClawHub

`.clawhubignore` excludes binary and generated assets from the publish candidate, including PDFs, PNG previews, DOCX files, fonts, logos, `preview/`, `output/`, caches, virtual environments, local env files, and temporary files.

The checkout-only quality validator, `scripts/validate_quality.py`, is also excluded. Run it from a full repository checkout, where it can inspect the source tree and use the development tools. The GitHub quality workflow runs the same validator on pushes and pull requests. It is not available inside an installed ClawHub bundle.

The excluded binary and generated assets remain part of the GitHub repository for brand presentation, examples, local demos, and generated artifact previews. They are not part of the ClawHub text bundle.

## License And Brand Boundary

ClawHub publishes skills under MIT-0. The text/code bundle can be used under ClawHub's publishing terms, but CompleteTech LLC names, logos, seals, and other brand assets remain reserved. Publishing this text bundle does not grant a trademark or brand-asset license and does not relicense excluded binary brand assets.

## Runtime Dependencies

Runtime requirements are declared in `SKILL.md` under `metadata.openclaw`.

- All Python-backed skills require `python3`.
- PDF/generator skills declare `reportlab` where PDF rendering is used.
- The contract skill declares `jinja2`.
- `pyyaml` is used by checkout quality/audit tooling to parse YAML metadata; the envelope generator does not need it.
- Optional PNG preview dependencies such as `pypdfium2` and `pillow` are GitHub/local-demo conveniences, not required for the ClawHub core workflow unless a user intentionally runs PNG preview generation.
- `scripts/validate_quality.py` is checkout tooling and is excluded from the published bundle. It validates repository quality and bundle candidates; it is not a runtime dependency of the envelope generator.

## Local Readiness Check

Run checkout checks from the root of a full repository checkout:

```bash
python3 scripts/validate_quality.py
```

The validator checks lint, Python compilation, structured-file parsing, Mermaid rendering, smoke tests, Pyright where configured, and ClawHub bundle readiness. It does not publish to ClawHub. The staged text-only installation workflow is covered separately by this focused test, also run from the checkout root:

```bash
python3 -m unittest discover -s tests -p 'test_text_bundle_workflow.py' -v
```

That test stages only runtime files and documented example inputs in a temporary directory, then runs the generator there with the bundled configuration and example override. When the binary logo is omitted, generation should still succeed and create a nonempty PDF at the requested destination; the PDF is generated without the logo. The test also checks that a missing required override fails without creating a PDF.

The shared package contract test includes `file:///etc/passwd` as a synthetic rejected-link fixture. The test checks that this URI is rejected and never reads the referenced path.

## Publishing

Do not publish automatically. Use the ClawHub CLI only after explicit approval and an authenticated owner context, for example:

```bash
clawhub skill publish . --owner <owner> --version <semver>
```
