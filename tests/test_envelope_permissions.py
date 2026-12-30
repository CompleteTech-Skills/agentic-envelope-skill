from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR_PATH = REPO_ROOT / "generate_envelope.py"

# Minimal valid 1x1 PNG image so tests stay synthetic and avoid reading repo assets.
SYNTHETIC_LOGO_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+X2ZkAAAAASUVORK5CYII="
)

CHILD_HARNESS = r"""
import json
import os
import runpy
import socket
import subprocess
import sys
from pathlib import Path

events_path = Path(sys.argv[1])
mode = sys.argv[2]
generator_path = sys.argv[3]
cli_args = sys.argv[4:]

events = []


def record_and_block(kind, detail):
    events.append({"kind": kind, "detail": str(detail)})
    raise PermissionError(f"Blocked {kind}: {detail}")


def install_guards():
    def _blocked_dns(name):
        def _wrapper(*args, **kwargs):
            record_and_block("dns", f"socket.{name}({args!r})")
        return _wrapper

    for fn_name in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo"):
        if hasattr(socket, fn_name):
            setattr(socket, fn_name, _blocked_dns(fn_name))

    def _blocked_net(name):
        def _wrapper(*args, **kwargs):
            record_and_block("network", f"socket.{name}({args!r})")
        return _wrapper

    for fn_name in ("create_connection", "create_server"):
        if hasattr(socket, fn_name):
            setattr(socket, fn_name, _blocked_net(fn_name))

    for method_name in ("connect", "connect_ex", "bind", "sendto", "sendmsg"):
        if hasattr(socket.socket, method_name):
            setattr(socket.socket, method_name, _blocked_net(f"socket.{method_name}"))

    def _blocked_proc(name):
        def _wrapper(*args, **kwargs):
            record_and_block("subprocess", f"{name}({args!r})")
        return _wrapper

    subprocess.Popen = _blocked_proc("subprocess.Popen")
    for fn_name in ("system", "popen", "posix_spawn", "posix_spawnp", "fork"):
        if hasattr(os, fn_name):
            setattr(os, fn_name, _blocked_proc(f"os.{fn_name}"))
    for attr in dir(os):
        if attr.startswith(("exec", "spawn")):
            setattr(os, attr, _blocked_proc(f"os.{attr}"))

    dns_events = {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo"}
    net_events = {"socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg"}
    proc_events = {"subprocess.Popen", "os.system", "os.posix_spawn", "os.fork", "os.exec"}

    def _audit_hook(event, args):
        if event in dns_events:
            record_and_block("dns", f"audit:{event}({args!r})")
        elif event in net_events:
            record_and_block("network", f"audit:{event}({args!r})")
        elif event in proc_events:
            record_and_block("subprocess", f"audit:{event}({args!r})")

    sys.addaudithook(_audit_hook)


install_guards()

try:
    if mode == "control":
        try:
            socket.getaddrinfo("blocked.invalid", 80)
        except Exception:
            pass

        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect(("127.0.0.1", 9))
        except Exception:
            pass
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

        try:
            subprocess.run([sys.executable, "-c", "pass"], check=False)
        except Exception:
            pass
    elif mode == "generate":
        sys.argv = [generator_path, *cli_args]
        runpy.run_path(generator_path, run_name="__main__")
    else:
        raise ValueError(f"Unknown harness mode: {mode}")
finally:
    events_path.write_text(json.dumps(events), encoding="utf-8")
"""


def snapshot_tree(root: Path) -> dict[str, tuple[str, str | None]]:
    """Capture relative entry types and SHA-256 digests for all files under root."""
    snapshot: dict[str, tuple[str, str | None]] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_dir():
            snapshot[rel] = ("dir", None)
        elif path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            snapshot[rel] = ("file", digest)
    return snapshot


def create_synthetic_workspace(root: Path) -> dict[str, Path]:
    """Populate a temporary workspace with synthetic configs, logo, and sentinel files."""
    inputs_dir = root / "inputs"
    unrelated_dir = root / "unrelated"
    inputs_dir.mkdir(parents=True)
    unrelated_dir.mkdir(parents=True)

    logo_path = inputs_dir / "logo.png"
    logo_path.write_bytes(SYNTHETIC_LOGO_PNG)

    base_ini = inputs_dir / "base.ini"
    base_ini.write_text(
        "\n".join([
            "[provider]",
            "legal_name = Example Sender LLC",
            "trade_name = Example Sender",
            "address_line1 = 100 Synthetic Way",
            "city = Exampleton",
            "state = EX",
            "postal_code = 00001",
            "country = USA",
            "",
            "[client]",
            "legal_name = Default Recipient Inc.",
            "trade_name = Default Recipient",
            "address_line1 = 200 Placeholder Blvd",
            "city = Sample City",
            "state = EX",
            "postal_code = 00002",
            "country = USA",
            "",
            "[branding]",
            f"logo_path = {logo_path}",
            "logo_monogram = EX",
            "brand_name = Example Sender",
            "brand_tagline = Synthetic test fixture",
            "watermark_enabled = no",
            "",
            "[envelope]",
            "recipient_attention = Attn: Test Desk",
            "postage_box_text = POSTAGE",
            "include_return_address = yes",
            "footer_note = Synthetic envelope permission test",
            "",
        ]),
        encoding="utf-8",
    )

    override_ini = inputs_dir / "override.ini"
    override_ini.write_text(
        "\n".join([
            "[client]",
            "legal_name = Override Recipient Co.",
            "trade_name = Override Recipient",
            "address_line1 = 300 Fixture Lane",
            "address_line2 = Suite 4",
            "city = Testburg",
            "state = EX",
            "postal_code = 00003",
            "country = USA",
            "",
            "[envelope]",
            "recipient_attention = Attn: Mailroom",
            "",
        ]),
        encoding="utf-8",
    )

    sentinel_nested = unrelated_dir / "sentinel.txt"
    sentinel_nested.write_text("unrelated nested sentinel\n", encoding="utf-8")

    sentinel_top = root / "sentinel.txt"
    sentinel_top.write_text("unrelated top-level sentinel\n", encoding="utf-8")

    return {
        "base_ini": base_ini,
        "override_ini": override_ini,
        "logo_path": logo_path,
        "sentinel_nested": sentinel_nested,
        "sentinel_top": sentinel_top,
    }


def run_isolated_child(
    mode: str,
    args: list[str],
    cwd: Path,
    report_dir: Path,
) -> tuple[subprocess.CompletedProcess[str], list[dict[str, str]]]:
    events_path = report_dir / f"events-{mode}.json"
    env = {
        "PYTHONDONTWRITEBYTECODE": "1",
        "PATH": os.environ.get("PATH", ""),
        "TMPDIR": str(report_dir),
    }
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", CHILD_HARNESS, str(events_path), mode, str(GENERATOR_PATH), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    events = json.loads(events_path.read_text(encoding="utf-8"))
    return proc, events


class EnvelopePermissionTests(unittest.TestCase):
    def test_guards_detect_and_block_swallowed_attempts(self) -> None:
        with tempfile.TemporaryDirectory() as workspace_tmp, tempfile.TemporaryDirectory() as report_tmp:
            workspace = Path(workspace_tmp)
            report_dir = Path(report_tmp)
            sentinel = workspace / "sentinel.txt"
            sentinel.write_text("unchanged\n", encoding="utf-8")
            before = snapshot_tree(workspace)

            proc, events = run_isolated_child("control", [], cwd=workspace, report_dir=report_dir)

            self.assertEqual(proc.returncode, 0, msg=f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}")
            recorded_kinds = {event["kind"] for event in events}
            self.assertEqual(recorded_kinds, {"dns", "network", "subprocess"}, msg=f"events={events!r}")
            self.assertEqual(snapshot_tree(workspace), before)

    def test_generate_creates_only_requested_pdf_and_parents_without_network_or_subprocess(self) -> None:
        repo_pycache_before = (REPO_ROOT / "__pycache__").exists()
        repo_pycache_files_before = (
            set((REPO_ROOT / "__pycache__").iterdir()) if repo_pycache_before else set()
        )

        with tempfile.TemporaryDirectory() as workspace_tmp, tempfile.TemporaryDirectory() as report_tmp:
            workspace = Path(workspace_tmp)
            report_dir = Path(report_tmp)
            fixtures = create_synthetic_workspace(workspace)
            out_pdf = workspace / "output" / "nested" / "envelope.pdf"
            before = snapshot_tree(workspace)

            proc, events = run_isolated_child(
                "generate",
                [
                    "--config",
                    str(fixtures["base_ini"]),
                    str(fixtures["override_ini"]),
                    "--out",
                    str(out_pdf),
                ],
                cwd=workspace,
                report_dir=report_dir,
            )

            after = snapshot_tree(workspace)

            self.assertEqual(proc.returncode, 0, msg=f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}")
            self.assertEqual(events, [], msg=f"unexpected blocked events: {events!r}")

            for rel_path, entry in before.items():
                self.assertIn(rel_path, after, msg=f"existing entry disappeared: {rel_path}")
                self.assertEqual(after[rel_path], entry, msg=f"existing entry changed: {rel_path}")

            new_entries = set(after) - set(before)
            self.assertEqual(new_entries, {"output", "output/nested", "output/nested/envelope.pdf"})

            pdf_bytes = out_pdf.read_bytes()
            self.assertGreater(len(pdf_bytes), 0)
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"), msg="output does not start with PDF header")

        repo_pycache_after = (REPO_ROOT / "__pycache__").exists()
        self.assertEqual(repo_pycache_after, repo_pycache_before, msg="unexpected __pycache__ change in repo root")
        if repo_pycache_before:
            self.assertEqual(set((REPO_ROOT / "__pycache__").iterdir()), repo_pycache_files_before)

    def test_missing_override_fails_without_creating_output_or_side_effects(self) -> None:
        with tempfile.TemporaryDirectory() as workspace_tmp, tempfile.TemporaryDirectory() as report_tmp:
            workspace = Path(workspace_tmp)
            report_dir = Path(report_tmp)
            fixtures = create_synthetic_workspace(workspace)
            missing_override = workspace / "inputs" / "missing_override.ini"
            out_pdf = workspace / "missing_run" / "nested" / "envelope.pdf"
            before = snapshot_tree(workspace)

            proc, events = run_isolated_child(
                "generate",
                [
                    "--config",
                    str(fixtures["base_ini"]),
                    str(missing_override),
                    "--out",
                    str(out_pdf),
                ],
                cwd=workspace,
                report_dir=report_dir,
            )

            after = snapshot_tree(workspace)

            self.assertNotEqual(proc.returncode, 0, msg="expected non-zero exit for missing override")
            self.assertIn("Missing config file", proc.stderr)
            self.assertEqual(events, [], msg=f"unexpected blocked events: {events!r}")
            self.assertEqual(after, before, msg="failed run modified workspace filesystem")


if __name__ == "__main__":
    unittest.main()
