#!/usr/bin/env python3
"""Validate the cold-email-agent skill and build the Agensi upload ZIP.

Usage (from the repository root):
    python tools/package_skill.py              # SKILL.md at the ZIP root (default)
    python tools/package_skill.py --nested     # cold-email-agent/SKILL.md inside one folder

Checks: SKILL.md frontmatter, every path SKILL.md mentions exists, an allowlist of files
only, no symlinks, text files only, no secrets, size under 50 MB. Builds a byte-for-byte
reproducible ZIP (fixed timestamps, sorted entries).
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO / "skills" / "cold-email-agent"
DEFAULT_OUT = REPO / "dist" / "cold-email-agent-agensi.zip"
MAX_BYTES = 50 * 1024 * 1024

ROOT_FILES = {"SKILL.md", "README.md", "LICENSE", "requirements.txt", ".env.example"}
ROOT_DIRS = {"scripts", "references", "assets"}
SKIP_PARTS = {"__pycache__", ".venv", "venv", ".pytest_cache", ".git"}
SKIP_NAMES = {".env", ".DS_Store", "Thumbs.db"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".log"}

SECRET_PATTERNS = [
    re.compile(r"sk-or-v1-[0-9a-f]{20,}"),
    re.compile(r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{32,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def check_frontmatter(text: str) -> dict:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.S)
    if not m:
        fail("SKILL.md must start with YAML frontmatter between --- lines")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    name, desc = meta.get("name", ""), meta.get("description", "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        fail(f"frontmatter name {name!r} must be lowercase letters, numbers and hyphens")
    if name != SKILL_DIR.name:
        fail(f"frontmatter name {name!r} must match folder name {SKILL_DIR.name!r}")
    if not desc or len(desc) > 1024:
        fail("frontmatter description must be present and at most 1024 characters")
    if len(m.group(2).strip()) < 200:
        fail("SKILL.md needs instructions below the frontmatter")
    print(f"ok   frontmatter: name={name}, description={len(desc)} chars")
    return meta


def check_references(text: str) -> None:
    paths = set(re.findall(r"`((?:scripts|references|assets)/[A-Za-z0-9_.*/-]+)", text))
    paths |= {p for p in re.findall(r"`([A-Za-z.]+\.(?:md|txt|example))`", text)
              if (SKILL_DIR / p).name in ROOT_FILES}
    missing = []
    for p in sorted(paths):
        p = p.rstrip(".")
        hits = list(SKILL_DIR.glob(p)) if "*" in p else [SKILL_DIR / p]
        if not any(h.exists() for h in hits):
            missing.append(p)
    if missing:
        fail(f"SKILL.md references missing files: {missing}")
    print(f"ok   {len(paths)} referenced paths exist")


def collect() -> list[Path]:
    files = []
    for path in sorted(SKILL_DIR.rglob("*")):
        rel = path.relative_to(SKILL_DIR)
        if path.is_symlink():
            fail(f"symlink not allowed: {rel}")
        if path.is_dir() or SKIP_PARTS & set(rel.parts) or path.name in SKIP_NAMES \
                or path.suffix in SKIP_SUFFIXES:
            continue
        top = rel.parts[0]
        if len(rel.parts) == 1 and top not in ROOT_FILES:
            fail(f"unexpected file at skill root: {rel}")
        if len(rel.parts) > 1 and top not in ROOT_DIRS:
            fail(f"unexpected folder in skill: {top}/")
        files.append(path)
    for required in ("SKILL.md", "README.md"):
        if not (SKILL_DIR / required).is_file():
            fail(f"missing {required}")
    return files


def scan(files: list[Path]) -> None:
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            fail(f"binary or non-UTF-8 file not allowed: {path.relative_to(SKILL_DIR)}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                fail(f"possible secret in {path.relative_to(SKILL_DIR)} ({pattern.pattern[:20]}...)")
    print(f"ok   {len(files)} files: text only, no secrets found")


def build(files: list[Path], out: Path, nested: bool) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"{SKILL_DIR.name}/" if nested else ""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            arcname = prefix + path.relative_to(SKILL_DIR).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if path.suffix == ".py" else 0o644) << 16
            # Normalise line endings so the ZIP is identical on every OS.
            data = path.read_bytes().replace(b"\r\n", b"\n")
            zf.writestr(info, data)
    size = out.stat().st_size
    if size > MAX_BYTES:
        fail(f"ZIP is {size} bytes, over the 50 MB limit")
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
        if zf.testzip() is not None:
            fail("ZIP integrity check failed")
    root_skill = f"{prefix}SKILL.md"
    if root_skill not in names:
        fail(f"{root_skill} not found in ZIP")
    top_level = sorted({n[len(prefix):].split("/")[0] + ("/" if "/" in n[len(prefix):] else "")
                        for n in names})
    shown = out.relative_to(REPO) if out.is_relative_to(REPO) else out
    print(f"ok   built {shown} ({size:,} bytes, {len(names)} files)")
    print(f"     top level{' (inside ' + prefix + ')' if nested else ''}: {', '.join(top_level)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="Output ZIP path")
    parser.add_argument("--nested", action="store_true",
                        help="Wrap files in a single cold-email-agent/ folder")
    args = parser.parse_args()
    out = args.out or (DEFAULT_OUT.with_name("cold-email-agent-agensi-nested.zip")
                       if args.nested else DEFAULT_OUT)
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    check_frontmatter(text)
    check_references(text)
    files = collect()
    scan(files)
    build(files, out.resolve(), args.nested)


if __name__ == "__main__":
    main()
