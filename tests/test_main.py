"""Offline tests for skills/cold-email-agent/scripts/main.py.

Live-generation tests use the real `openai` client against a local stub
OpenAI-compatible server, so nothing leaves the machine and nothing is billed.

Run from the repository root:  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "cold-email-agent"
SCRIPT = SKILL / "scripts" / "main.py"
SAMPLE_LEADS = SKILL / "assets" / "sample_leads.csv"
SAMPLE_SUPPRESS = SKILL / "assets" / "sample_suppression.txt"

try:
    import openai  # noqa: F401
    HAVE_OPENAI = True
except ImportError:
    HAVE_OPENAI = False

try:
    import dotenv  # noqa: F401
    HAVE_DOTENV = True
except ImportError:
    HAVE_DOTENV = False

LABELLED = ("**Subject:** Quick idea for {who}\n\nBody: Hi there, short pitch here.\n\n"
            "CTA: Open to a 10-minute call?\n\nFollow-up: Just bumping this up.")


class Stub(BaseHTTPRequestHandler):
    requests: list = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stub.requests.append({"path": self.path, "auth": self.headers.get("Authorization"),
                              "body": body})
        model = body["model"]
        if model == "stub-401":
            return self._send(401, {"error": {"message": "bad key", "code": 401}})
        if model == "stub-404":
            return self._send(404, {"error": {"message": "no such model", "code": 404}})
        content = {"stub-empty": "", "stub-formula": "=HYPERLINK(\"x\")"}.get(
            model, LABELLED.format(who="you"))
        self._send(200, {
            "id": "cmpl-test", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class CliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Stub.requests.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, key=True, model="stub-ok", stdin=None):
        env = {k: v for k, v in os.environ.items()
               if k not in ("LLM_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY",
                            "LLM_MODEL", "LLM_BASE_URL", "LLM_MAX_TOKENS")}
        env.update({"LLM_BASE_URL": self.base_url, "PYTHONIOENCODING": "utf-8"})
        if model:
            env["LLM_MODEL"] = model
        if key:
            env["OPENROUTER_API_KEY"] = "test-key-not-real"
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.cwd, env=env,
                              input=stdin, capture_output=True, text=True, encoding="utf-8",
                              timeout=60)

    def read_csv(self, name):
        with (self.cwd / name).open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    # ---- no network needed -------------------------------------------------

    def test_list_templates(self):
        r = self.run_cli("--list-templates", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        templates = json.loads(r.stdout)
        self.assertEqual(len(templates), 25)
        self.assertEqual([t["id"] for t in templates], list(range(1, 26)))

    def test_dry_run_single_keeps_original_prompt(self):
        r = self.run_cli("--sender", "A SaaS copywriter", "--offer", "Rewrites",
                         "--target", "Founders", "--dry-run", key=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        for line in ("You are a high-converting cold email and DM writer.",
                     "- Sender: A SaaS copywriter", "- Tone: friendly",
                     "Subject: [catchy subject line]", "Follow-up: [message to send 1 day later]"):
            self.assertIn(line, r.stdout)
        self.assertEqual(Stub.requests, [])

    def test_dry_run_batch_suppression_and_dedupe(self):
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--suppress", str(SAMPLE_SUPPRESS),
                         "--sender", "S", "--offer", "O", "--dry-run", "--out", "d.csv", key=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = self.read_csv("d.csv")
        self.assertEqual([x["status"] for x in rows],
                         ["dry_run", "dry_run", "dry_run", "duplicate", "suppressed"])
        self.assertIn("Jordan Lee, Head of Marketing at Brightline Analytics", rows[0]["prompt"])
        self.assertNotIn("@", rows[0]["prompt"])          # emails never reach the prompt
        self.assertNotIn("jordan", r.stderr.lower())       # progress log has no lead data

    def test_missing_key(self):
        if (SKILL / ".env").exists():
            self.skipTest("a local .env exists in the skill folder")
        r = self.run_cli("--sender", "a", "--offer", "b", "--target", "c", key=False)
        self.assertEqual(r.returncode, 3)
        self.assertIn("No API key", r.stderr)

    def test_input_errors(self):
        self.assertEqual(self.run_cli("--template", "99", "--target", "x", "--dry-run").returncode, 2)
        self.assertEqual(self.run_cli("--template", "3", "--target", "x", "--dry-run").returncode, 2)
        self.assertEqual(self.run_cli("--sender", "a", "--dry-run").returncode, 2)
        self.assertEqual(self.run_cli("--leads", "nope.csv", "--dry-run").returncode, 2)
        (self.cwd / "bad.csv").write_text("foo,bar\n1,2\n", encoding="utf-8")
        self.assertEqual(self.run_cli("--leads", "bad.csv", "--dry-run").returncode, 2)

    def test_overwrite_protection(self):
        (self.cwd / "d.csv").write_text("keep", encoding="utf-8")
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--sender", "S", "--offer", "O",
                         "--dry-run", "--out", "d.csv")
        self.assertEqual(r.returncode, 2)
        self.assertEqual((self.cwd / "d.csv").read_text(encoding="utf-8"), "keep")

    @unittest.skipUnless(HAVE_DOTENV, "python-dotenv not installed")
    def test_placeholder_key_is_rejected(self):
        if (SKILL / ".env").exists():
            self.skipTest("a local .env exists in the skill folder")
        (self.cwd / ".env").write_text("OPENROUTER_API_KEY=your-openrouter-api-key\n",
                                       encoding="utf-8")
        r = self.run_cli("--check", key=False)
        self.assertEqual(r.returncode, 3)
        self.assertIn("API key:     MISSING", r.stdout)

    @unittest.skipUnless(HAVE_DOTENV, "python-dotenv not installed")
    def test_env_file_loaded_from_cwd(self):
        (self.cwd / ".env").write_text("LLM_MODEL=from-dotenv\n", encoding="utf-8")
        env_model = self.run_cli("--check", model=None)
        self.assertIn("from-dotenv", env_model.stdout)

    # ---- stub server (real openai client, no internet) ---------------------

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_single_live_json(self):
        r = self.run_cli("--sender", "S", "--offer", "O", "--target", "T", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["subject"], "Quick idea for you")
        self.assertEqual(out["cta"], "Open to a 10-minute call?")
        self.assertEqual(out["follow_up"], "Just bumping this up.")
        req = Stub.requests[0]
        self.assertEqual(req["path"], "/v1/chat/completions")
        self.assertEqual(req["auth"], "Bearer test-key-not-real")
        self.assertEqual(req["body"]["max_tokens"], 700)

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_interactive_mode_original_workflow(self):
        r = self.run_cli(stdin="A SaaS copywriter\nRewrites\nFounders\ncasual\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Your Cold Email Output:", r.stdout)
        self.assertIn("Subject:", r.stdout)
        self.assertIn("- Tone: casual", Stub.requests[0]["body"]["messages"][0]["content"])

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_batch_live_csv_and_jsonl(self):
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--suppress", str(SAMPLE_SUPPRESS),
                         "--sender", "S", "--offer", "O", "--out", "out/drafts.csv")
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = self.read_csv("out/drafts.csv")
        self.assertEqual(sum(x["status"] == "ok" for x in rows), 3)
        self.assertEqual(len(Stub.requests), 3)
        self.assertEqual(rows[0]["email"], "jordan@brightline.example.com")  # input kept
        self.assertEqual(rows[0]["subject"], "Quick idea for you")
        for req in Stub.requests:
            self.assertNotIn("@", req["body"]["messages"][0]["content"])
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--sender", "S", "--offer", "O",
                         "--template", "9", "--limit", "2", "--out", "d.jsonl")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [json.loads(x) for x in (self.cwd / "d.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["template_id"], 9)
        self.assertIn("Task: Write a cold email pitching SEO to local businesses.",
                      Stub.requests[-1]["body"]["messages"][0]["content"])

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_csv_formula_injection_guard(self):
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--sender", "S", "--offer", "O",
                         "--limit", "1", "--out", "d.csv", model="stub-formula")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.read_csv("d.csv")[0]["raw"].startswith("'="))

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_provider_errors(self):
        r = self.run_cli("--sender", "S", "--offer", "O", "--target", "T", model="stub-401")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Authentication failed", r.stderr)
        self.assertNotIn("test-key-not-real", r.stderr + r.stdout)
        r = self.run_cli("--sender", "S", "--offer", "O", "--target", "T", model="stub-404")
        self.assertIn("not found", r.stderr)
        r = self.run_cli("--leads", str(SAMPLE_LEADS), "--sender", "S", "--offer", "O",
                         "--out", "d.csv", model="stub-empty")
        self.assertEqual(r.returncode, 1)
        rows = self.read_csv("d.csv")
        self.assertTrue(all(x["status"] in ("error", "duplicate") for x in rows))
        self.assertIn("empty response", rows[0]["error"])

    @unittest.skipUnless(HAVE_OPENAI, "openai package not installed")
    def test_unreachable_endpoint(self):
        env_url = self.base_url
        try:
            self.base_url = "http://127.0.0.1:9/v1"
            r = self.run_cli("--sender", "S", "--offer", "O", "--target", "T", "--timeout", "5")
        finally:
            self.base_url = env_url
        self.assertEqual(r.returncode, 1)
        self.assertIn("Could not reach", r.stderr)


if __name__ == "__main__":
    unittest.main()
