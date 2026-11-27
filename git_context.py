"""Collect working tree changes using Git's machine-readable status format."""

import os
from pathlib import Path
import re
import subprocess


class DraftError(Exception):
    """An error suitable for display to the CLI user."""


def git(*args, diff_files=False):
    command = ["git", "--literal-pathspecs", *args]
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode and not (diff_files and proc.returncode == 1):
        raise DraftError(f"git {args[0]} 실패 (종료 코드 {proc.returncode}). 저장소 상태와 파일 접근 권한을 확인하세요.")
    return proc.stdout


SENSITIVE = re.compile(
    r"(?:^|/)(?:\.env(?:\..*)?|\.npmrc|\.pypirc|\.netrc|id_(?:rsa|dsa|ecdsa|ed25519)"
    r"|credentials(?:\.[^/]*)?|secrets?(?:\.[^/]*)?|[^/]*\.(?:pem|key|p12|pfx))$", re.I)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
TOKEN = re.compile(r"(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)[A-Za-z0-9_-]{6,}|AKIA[A-Z0-9]{16}")
ASSIGN = re.compile(
    r"""(?i)(\b(?:[\w-]*(?:api[_-]?key|access[_-]?key|token|secret|password)|authorization)["']?\s*[:=]\s*).*""")
BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")


def mask(value):
    key = os.environ.get("AI_API_KEY", "").strip()
    if key:
        value = value.replace(key, "[가림]")
    value = ASSIGN.sub(r"\1[가림]", value)
    value = BEARER.sub("Bearer [가림]", value)
    return EMAIL.sub("[이메일]", TOKEN.sub("[가림]", value))


def changes():
    if not Path(".git").exists():
        raise DraftError("Git 프로젝트 루트에서 실행하세요 (.git 필요).")
    raw = git("status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all")
    return [(os.fsdecode(row[:2]), os.fsdecode(row[3:])) for row in raw.split(b"\0") if row]


DIFF_OPTIONS = ["--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"]


def patches(state, path):
    if state == "??":
        file = Path(path)
        if file.is_file() and not file.is_symlink():
            yield "신규", git("diff", *DIFF_OPTIONS, "--no-index", "--", os.devnull, path, diff_files=True)
        return
    if state[0] != " ":
        yield "스테이징", git("diff", *DIFF_OPTIONS, "--cached", "--", path)
    if state[1] != " ":
        yield "작업 트리", git("diff", *DIFF_OPTIONS, "--", path)


def collect(rows, safe, max_files, max_lines, reason):
    files = []
    line_count = 0
    omitted = 0
    clipped = False
    # Bound the payload even when a generated file consists of one very long line.
    remaining_chars = 60_000
    for state, path in rows:
        if Path(path).name.lower() == ".env":
            omitted += 1
            continue
        if (safe and SENSITIVE.search(path)) or len(files) >= max_files or line_count >= max_lines or remaining_chars <= 0:
            omitted += 1
            continue
        entry = {"status": state, "path": mask(path) if safe else path, "patches": []}
        for label, raw in patches(state, path):
            content = raw.decode("utf-8", "replace")
            if safe and re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", content):
                entry["patches"].append({"area": label, "omitted": "개인키가 포함된 diff 제외"})
                continue
            if safe:
                content = mask(content)
            lines = content.splitlines(keepends=True)
            chunk = "".join(lines[:max_lines - line_count])[:remaining_chars]
            clipped |= len(chunk) < len(content)
            remaining_chars -= len(chunk)
            line_count += len(chunk.splitlines())
            if chunk:
                entry["patches"].append({"area": label, "diff": chunk})
        files.append(entry)
    return {"files": files, "omitted_files": omitted, "truncated": clipped,
            "reason": mask(reason) if safe else reason}, line_count
