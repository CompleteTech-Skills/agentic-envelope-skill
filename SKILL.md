---
name: agentic-envelope-skill
description: "Generate branded CompleteTech LLC #10 envelope PDFs or prepare delivery packaging for verified artifacts. Use when creating an addressed envelope, organizing attachments for mailing or external delivery, or checking delivery readiness for contracts, certificates, invoices, proposals, and notices."
version: 1.0.3
metadata:
  openclaw:
    skillKey: agentic-envelope-skill
    homepage: https://github.com/CompleteTech-Skills/agentic-envelope-skill
    requires:
      bins:
        - python3
    install:
      - kind: uv
        package: pyyaml==6.0.3
      - kind: uv
        package: reportlab==4.5.1
---

# Agentic Envelope Skill

## Purpose

Generate branded CompleteTech LLC #10 addressed envelope PDFs and delivery package metadata.

## System Boundary

This skill owns packaging, addressed envelopes, recipient metadata, attachment lists, output filenames, delivery-readiness checks, and mailing/delivery notes. It does not write the contract, proposal, invoice, certificate, proof asset, delivery record, or email body. Use the orchestrator to decide when this skill is needed, and use `agentic-security-review-skill` before packaging sensitive attachments or external-action workflows.

## Resource Guide

- `generate_envelope.py` and `config.ini` are bundled runtime inputs.
- `examples/client_address_override.ini` and `examples/northwind_address.ini` are bundled synthetic override inputs.
- `assets/logo.png` is checkout artwork used by the default branding config. It may be absent from text-only installs; the generator then draws the configured `logo_monogram` (`CT`) as a fallback.
- `output/` is a generated-output location. Choose a new `--out` path for each run; it is not a bundled input.
- Source documents and proofs belong to their authoring skills. Use `agentic-security-review-skill` to review sensitive attachments and external-action workflows before packaging them.

## Runtime Permissions

This skill needs local filesystem access only for its documented envelope workflow:

- Reads bundled config files, recipient override INI files, and the configured local logo path.
- Writes only to the user-selected `--out` path or default `output/addressed_envelope.pdf`.
- Runs the local Python entry point `generate_envelope.py`.
- Does not require network access, credential access, persistence, privilege escalation, or destructive file operations.

## Required Inputs

For a normal envelope run, collect:

1. recipient name or organization
2. recipient mailing address
3. optional attention line
4. artifact paths or attachment names when creating a delivery package
5. delivery mode: physical mail, digital attachment package, or internal archive

Provider return address, branding, postage box text, and print-layout defaults come from config unless the user asks to override them.

## Outputs

The CLI and the agent produce separate results:

- The `generate_envelope.py` CLI writes one envelope PDF to the selected `--out` path (or `output/addressed_envelope.pdf` by default). It does not create an attachment manifest or approve delivery.
- The agent returns delivery-package notes in its response: an attachment manifest with verified artifact paths, recipient, delivery mode, approval status, and missing facts; suggested filenames when useful; and a readiness state of draft, ready for review, approved to send, or blocked. Do not represent these notes as a generated file unless the user separately asks for one.

Example when approval is missing:

```text
Delivery readiness: blocked
Recipient: Northwind Trading Co.
Attachments: northwind_agreement.pdf
Approval status: not provided
Missing facts: approval from the designated owner
Next step: obtain and verify approval before external delivery
```

## Quality Rules

- Do not invent recipient names, mailing addresses, email addresses, or approval status.
- Do not package sensitive attachments for external delivery until recipient and approval status are verified.
- Keep business content in the source skill: contracts, invoices, certificates, proposals, proof, and email copy stay outside this skill.
- Use `TBD` or ask for missing delivery facts instead of guessing.

## How to Run

From the skill root, use a bundled synthetic override and a fresh output path:

```bash
python generate_envelope.py \
  --config config.ini examples/client_address_override.ini \
  --out output/client-envelope-run-01.pdf
```

For the bundled Northwind example, choose another fresh path:

```bash
python generate_envelope.py \
  --config config.ini examples/northwind_address.ini \
  --out output/northwind-envelope-run-01.pdf
```

## Agent Operating Guidance

1. Confirm or collect the recipient organization/name and full mailing address.
2. Create or update an override INI instead of editing source defaults for one-off recipients. For a demonstration, use a bundled override as shown above.
3. Run `generate_envelope.py` with verified config inputs and a fresh `--out` path. The CLI output is only the envelope PDF.
4. Use `--no-return-address` only when the user asks to omit the sender address.
5. For attachment packaging, prepare manifest and readiness notes separately in the response. Record artifact paths, recipient, delivery mode, approval status, and missing facts. Never infer approval from a rendered PDF or a complete manifest.
6. Do not package sensitive attachments for external delivery until the recipient and approval status are verified and the sensitive attachment review has been completed.
7. Return the generated PDF path and remind the user to print at 100% scale when physical mailing is requested. A generated PDF does not authorize mailing or any other external action.

## Network Boundary

This skill is local-only. It does not include outbound network helpers, callbacks, or any helper that posts envelope run metadata to an external service.
