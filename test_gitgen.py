"""Exercise the CLI with real Git state and an in-memory Codyssey response."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import main


DRAFT = {
    "summary": ["인사말을 수정했습니다."],
    "commit": {"title": "가" * 73, "body": ["hello.txt 인사말 수정"]},
    "pr": {"title": "나" * 81, **{section: ["인사말 확인"] for section in main.SECTIONS}},
}


def response(draft):
    choice = {"message": {"content": json.dumps(draft, ensure_ascii=False)}}
    return BytesIO(json.dumps({"choices": [choice]}).encode())


class CLITest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(folder.name)
        self.git("init", "-q")
        dotenv = patch.object(main, "DOTENV", Path(folder.name) / ".env")
        dotenv.start()
        self.addCleanup(dotenv.stop)
        self.env = patch.dict(os.environ, {"AI_API_KEY": "test-only"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.transport = patch.object(main, "build_opener")
        self.open = self.transport.start().return_value.open
        self.addCleanup(self.transport.stop)

    def git(self, *args):
        subprocess.run(["git", *args], check=True, capture_output=True)

    def run_cli(self, *args):
        out, err = StringIO(), StringIO()
        with patch.object(sys, "argv", ["main.py", *args]), redirect_stdout(out), redirect_stderr(err):
            code = main.main()
        return code, out.getvalue(), err.getvalue()

    def test_clean_or_missing_key(self):
        del os.environ["AI_API_KEY"]
        self.assertIn("변경 사항이 없습니다", self.run_cli()[1])
        Path("hello.txt").touch()
        code, _, err = self.run_cli("commit")
        self.assertEqual(code, 1)
        self.assertIn("AI_API_KEY", err)
        self.open.assert_not_called()

    def test_dotenv_auth_and_precedence(self):
        Path("hello.txt").write_text("hi")
        Path(".env").write_text('# local\nOTHER_KEY=private-extra\nAI_API_KEY="file-value"\n')
        self.git("add", ".env")
        for expected in ("test-only", "file-value"):
            if expected == "file-value":
                del os.environ["AI_API_KEY"]
            self.open.return_value = response(DRAFT)
            code, _, _ = self.run_cli("commit", "--no-safe-mode")
            self.assertEqual(code, 0)
            req = self.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"), "Bearer " + expected)
            self.assertNotIn(b"private-extra", req.data)
            self.assertNotIn(b"file-value", req.data)

    def test_git_context_and_redaction(self):
        Path("hello.txt").write_text("first staged value\n")
        self.git("add", "hello.txt")
        Path("hello.txt").write_text("new working value\nalice@example.test\n")
        Path(".env.local").write_text("SHOULD_STAY_LOCAL=123\n")
        Path("note.txt").write_text("password: test-password-value\n")
        code, out, _ = self.run_cli("--preview")
        self.assertEqual(code, 0)
        content = json.loads(out)["messages"][1]["content"]
        for expected in ("first staged value", "new working value", "스테이징", "작업 트리", "신규", "[이메일]", "[가림]"):
            self.assertIn(expected, content)
        for sensitive in (".env.local", "SHOULD_STAY_LOCAL", "alice@example", "test-password-value"):
            self.assertNotIn(sensitive, content)
        self.assertIn("SHOULD_STAY_LOCAL", self.run_cli("--no-safe-mode", "--preview")[1])
        _, limited, _ = self.run_cli("--preview", "--max-files", "1", "--max-lines", "2")
        data = json.loads(json.loads(limited)["messages"][1]["content"])
        self.assertEqual(len(data["files"]), 1)
        self.assertTrue(data["truncated"])
        self.assertEqual(sum(len(p["diff"].splitlines()) for p in data["files"][0]["patches"]), 2)
        self.open.assert_not_called()

    def test_all_and_parameter_mapping(self):
        Path("hello.txt").write_text("안녕")
        self.open.return_value = response(DRAFT)
        code, out, err = self.run_cli("--reason", "첫 인사", "--max-tokens", "1200")
        self.assertEqual(code, 0)
        self.assertIn("요청 1회", err)
        for section in main.SECTIONS:
            self.assertIn(f"## {section}\n- ", out)
        self.assertIn("가" * 71 + "…\n", out)
        self.assertIn("나" * 79 + "…\n", out)
        req = self.open.call_args.args[0]
        self.assertEqual(req.full_url, main.ENDPOINT)
        self.assertEqual(req.get_header("Authorization"), "Bearer test-only")
        body = json.loads(req.data)
        self.assertEqual(body["max_completion_tokens"], 1200)
        self.assertNotIn("temperature", body)
        self.open.return_value = response(DRAFT)
        code, out, _ = self.run_cli("commit", "--model", "claude-sonnet-4", "--temperature", "0.2")
        self.assertEqual(code, 0)
        self.assertNotIn("--- PR Title ---", out)
        body = json.loads(self.open.call_args.args[0].data)
        self.assertEqual((body["model"], body["temperature"], body["max_tokens"]), ("claude-sonnet-4", 0.2, 2400))

    def test_format_repair_and_failure_limit(self):
        Path("hello.txt").touch()
        invalid = {**DRAFT, "pr": {**DRAFT["pr"], "Why": []}}
        self.open.side_effect = [response(invalid), response(DRAFT)]
        code, out, err = self.run_cli("pr")
        self.assertEqual(code, 0)
        self.assertNotIn("--- Commit Message ---", out)
        self.assertIn("요청 2회", err)
        self.open.side_effect = [response(invalid), response(invalid)]
        code, out, err = self.run_cli("pr")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("Why", err)
        self.assertIn("요청 2회", err)

    def test_transport_failures(self):
        Path("hello.txt").touch()
        for error, hint in [(HTTPError(main.ENDPOINT, 401, "Unauthorized", {}, None), "401"),
                            (URLError("network offline"), "network offline")]:
            with self.subTest(hint=hint):
                self.open.side_effect = error
                code, out, err = self.run_cli("pr")
                self.assertEqual((code, out), (1, ""))
                self.assertIn(hint, err)
                self.assertIn("요청 1회", err)


if __name__ == "__main__":
    unittest.main()
