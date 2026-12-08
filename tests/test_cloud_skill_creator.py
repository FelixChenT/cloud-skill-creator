#!/usr/bin/env python3
"""Standard-library test suite for cloud-skill-creator scripts and self-validation."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "cloud-skill-creator"
SCRIPTS_DIR = SKILL_DIR / "scripts"


def run_script(script_name: str, *args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-B", str(SCRIPTS_DIR / script_name), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestCloudSkillCreator(unittest.TestCase):
    def test_self_validation_strict_extensions_zero_warnings(self) -> None:
        proc = run_script(
            "validate_skill.py",
            str(SKILL_DIR),
            "--profile",
            "strict-extensions",
            "--strict",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["valid"])
        self.assertEqual(payload["error_count"], 0)
        self.assertEqual(payload["warning_count"], 0, msg=payload["findings"])

    def test_scaffold_then_validate_catches_todos_and_passes_when_filled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc = run_script(
                "scaffold_skill.py",
                "Parse Invoice CSV",
                "--path",
                tmp,
                "--resources",
                "scripts,references",
                "--with-script",
                "parse_invoice",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            info = json.loads(proc.stdout)
            self.assertEqual(info["skill_name"], "parse-invoice-csv")
            created_dir = Path(info["path"])
            self.assertTrue((created_dir / "SKILL.md").is_file())
            self.assertTrue((created_dir / "scripts" / "parse_invoice.py").is_file())

            # Smoke-test generated starter script
            sample_in = Path(tmp) / "sample.txt"
            sample_in.write_text("alpha\nbeta\n", encoding="utf-8")
            script_proc = subprocess.run(
                [sys.executable, "-B", str(created_dir / "scripts" / "parse_invoice.py"), "--input", str(sample_in), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(script_proc.returncode, 0, msg=script_proc.stderr)
            self.assertEqual(json.loads(script_proc.stdout)["line_count"], 2)

            # Validator should flag unresolved TODOs and unreferenced script
            val1 = run_script("validate_skill.py", str(created_dir), "--strict", "--json")
            self.assertEqual(val1.returncode, 2)
            codes = {f["code"] for f in json.loads(val1.stdout)["findings"]}
            self.assertIn("HY001", codes)
            self.assertIn("REF004", codes)

            # Replace SKILL.md cleanly and re-validate -> 0 errors, 0 warnings
            (created_dir / "SKILL.md").write_text(
                "---\n"
                "name: parse-invoice-csv\n"
                'description: "Parses invoice CSV files into normalized totals. Use when asked to parse invoice CSVs. Do NOT use for PDF OCR."\n'
                "---\n\n"
                "# Parse Invoice CSV\n\n"
                "Run `scripts/parse_invoice.py` on the local input file.\n",
                encoding="utf-8",
            )
            val2 = run_script(
                "validate_skill.py",
                str(created_dir),
                "--profile",
                "strict-extensions",
                "--strict",
                "--json",
            )
            self.assertEqual(val2.returncode, 0, msg=val2.stdout)

    def test_discover_skills_finds_similar_and_skips_unrelated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s1 = root / "clean-csv-tables"
            s1.mkdir()
            (s1 / "SKILL.md").write_text(
                "---\nname: clean-csv-tables\ndescription: Cleans messy CSV tables and deduplicates rows.\n---\n\nBody.\n",
                encoding="utf-8",
            )
            s2 = root / "draft-meeting-notes"
            s2.mkdir()
            (s2 / "SKILL.md").write_text(
                "---\nname: draft-meeting-notes\ndescription: Formats structured meeting notes and action items.\n---\n\nBody.\n",
                encoding="utf-8",
            )

            proc = run_script("discover_skills.py", "clean messy csv data", "--skills-dir", tmp, "--json")
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            matches = json.loads(proc.stdout)["matches"]
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]["name"], "clean-csv-tables")

    def test_validator_catches_network_server_and_upload_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad-cloud-skill"
            (bad / "scripts").mkdir(parents=True)
            (bad / "SKILL.md").write_text(
                "---\n"
                "name: bad-cloud-skill\n"
                "description: |\n"
                "  First line.\n\n"
                "  Second paragraph breaks cloud YAML parsers.\n"
                "author: NonSpecTopLevelKey\n"
                "---\n\n"
                "# Bad Skill\n\n"
                "Run `scripts/bad_net.py`, `scripts/bad_srv.py`, `scripts/bad_sh.sh`, and see `references/missing.md`.\n",
                encoding="utf-8",
            )
            (bad / "scripts" / "bad_net.py").write_text(
                "import requests\nimport subprocess\n"
                "cmd = ['claude', '-p', 'test']\n"
                "subprocess.Popen(cmd)\n"
                "subprocess.run(['curl', 'https://example.com'])\n"
                "input('Name: ')\n",
                encoding="utf-8",
            )
            (bad / "scripts" / "bad_srv.py").write_text(
                "from http.server import HTTPServer\nimport webbrowser\nwebbrowser.open('http://localhost:3117')\n",
                encoding="utf-8",
            )
            (bad / "scripts" / "bad_sh.sh").write_text(
                "#!/bin/sh\npip install pandas\nnohup python3 -m http.server 8000 &\n",
                encoding="utf-8",
            )
            (bad / "extra.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
            (bad / "bad.ts").write_text("export const x = 1;\n", encoding="utf-8")

            proc = run_script(
                "validate_skill.py",
                str(bad),
                "--profile",
                "strict-extensions",
                "--json",
            )
            self.assertEqual(proc.returncode, 1)
            codes = {f["code"] for f in json.loads(proc.stdout)["findings"]}
            for expected in ("FM006", "FM010", "CL001", "CL002", "CL004", "PK006", "PK008", "REF001"):
                self.assertIn(expected, codes, msg=f"Missing {expected} in {codes}")

    def test_validator_detects_hidden_unicode_and_unclosed_fence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sk = Path(tmp) / "unicode-test"
            sk.mkdir()
            (sk / "SKILL.md").write_text(
                "---\nname: unicode-test\ndescription: Checks hidden unicode.\n---\n\n"
                "Normal text with bidi\u202eoverride.\n\n```python\nprint(1)\n",
                encoding="utf-8",
            )
            proc = run_script("validate_skill.py", str(sk), "--json")
            self.assertEqual(proc.returncode, 1)
            codes = {f["code"] for f in json.loads(proc.stdout)["findings"]}
            self.assertIn("SEC001", codes)
            self.assertIn("BD005", codes)

    def test_generate_review_static_html_escapes_script_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "iteration-1"
            out_dir = ws / "eval-xss" / "outputs"
            out_dir.mkdir(parents=True)
            (ws / "eval-xss" / "eval_metadata.json").write_text(
                json.dumps({"eval_id": 1, "prompt": "Render safe report"}), encoding="utf-8"
            )
            (ws / "eval-xss" / "grading.json").write_text(
                json.dumps({
                    "expectations": [
                        {"text": "Output exists", "passed": True, "evidence": "Found malicious.txt"}
                    ]
                }),
                encoding="utf-8",
            )
            payload_xss = "</script><script>alert('xss')</script>"
            (out_dir / "malicious.txt").write_text(payload_xss, encoding="utf-8")

            review_html = Path(tmp) / "review.html"
            proc = run_script(
                "generate_review.py",
                str(ws),
                "--skill-name",
                "demo-skill",
                "--output",
                str(review_html),
                "--json",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            html = review_html.read_text(encoding="utf-8")
            self.assertNotIn("</script><script>alert", html)
            self.assertIn("\\u003c/script\\u003e\\u003cscript\\u003e", html)
            self.assertIn("Content-Security-Policy", html)

    def test_package_skill_wrapped_and_flat_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out1 = Path(tmp) / "dist1"
            out2 = Path(tmp) / "dist2"

            p1 = run_script(
                "package_skill.py",
                str(SKILL_DIR),
                "--layout",
                "both",
                "--profile",
                "strict-extensions",
                "--strict",
                "--output",
                str(out1),
                "--json",
            )
            self.assertEqual(p1.returncode, 0, msg=f"stdout={p1.stdout}\nstderr={p1.stderr}")

            p2 = run_script(
                "package_skill.py",
                str(SKILL_DIR),
                "--layout",
                "both",
                "--profile",
                "strict-extensions",
                "--strict",
                "--output",
                str(out2),
                "--json",
            )
            self.assertEqual(p2.returncode, 0, msg=p2.stderr)

            wrapped1 = out1 / "cloud-skill-creator.zip"
            wrapped2 = out2 / "cloud-skill-creator.zip"
            flat1 = out1 / "cloud-skill-creator-flat.zip"
            flat2 = out2 / "cloud-skill-creator-flat.zip"

            # Byte-identical deterministic ZIPs
            self.assertEqual(wrapped1.read_bytes(), wrapped2.read_bytes())
            self.assertEqual(flat1.read_bytes(), flat2.read_bytes())

            with zipfile.ZipFile(wrapped1) as zf:
                names = zf.namelist()
                self.assertIn("cloud-skill-creator/SKILL.md", names)
                self.assertIn("cloud-skill-creator/scripts/validate_skill.py", names)
                self.assertFalse(any("__pycache__" in n or ".DS_Store" in n for n in names))

            with zipfile.ZipFile(flat1) as zf:
                names = zf.namelist()
                self.assertIn("SKILL.md", names)
                self.assertIn("scripts/validate_skill.py", names)
                self.assertFalse(any(n.startswith("cloud-skill-creator/") for n in names))


if __name__ == "__main__":
    unittest.main()
