#!/usr/bin/env python3
"""Cold Email Agent: generate personalised cold outreach drafts with an LLM.

This is the upgraded main.py from the Cold Email Agent Starter Kit. Running it with
no arguments keeps the original interactive behaviour (four questions, then one
draft). Arguments add a non-interactive mode, CSV batch drafting, the 25-prompt
template pack and a dry-run mode that needs no API key.

The script only writes drafts. It never sends email.

Exit codes: 0 success, 1 one or more generations failed, 2 invalid input,
3 missing configuration (API key or dependency).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_FILE = SKILL_DIR / "assets" / "templates.json"

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "mistralai/mistral-small-3.2-24b-instruct"
DEFAULT_MAX_TOKENS = 700
DEFAULT_LIMIT = 100
MAX_FIELD_LEN = 500
MAX_MESSAGE_LEN = 4000

EXIT_OK, EXIT_FAILED, EXIT_INPUT, EXIT_CONFIG = 0, 1, 2, 3

LEAD_FIELDS = ("name", "role", "company", "industry", "notes")
OUTPUT_FIELDS = ("status", "template_id", "subject", "body", "cta", "follow_up", "raw", "error")

GUARDRAIL = ("Do not invent facts, statistics, client names, results or personal details "
             "that are not given above.")

KIND_FORMATS = {
    "email": "Format:\nSubject: [subject line]\nBody: [email under 120 words]",
    "follow_up": "Format:\nSubject: [subject line]\nBody: [follow-up email under 80 words]",
    "message": "Return only the message text.",
    "dm": "Return only the DM text, under 60 words.",
    "subject_line": "Return 5 subject line options, one per line, nothing else.",
    "cta": "Return 3 call-to-action options, one per line, nothing else.",
    "rewrite": "Return only the rewritten message.",
}


class InputError(Exception):
    """Bad user input. Exit code 2."""


class ConfigError(Exception):
    """Missing key or dependency. Exit code 3."""


# --------------------------------------------------------------------------- helpers

def clean(value, limit: int = MAX_FIELD_LEN) -> str:
    """Strip control characters, collapse whitespace and cap length."""
    if value is None:
        return ""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(value))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def load_env() -> None:
    """Load .env from the working directory, then from the skill folder.

    Values already set in the environment always win."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for candidate in (Path.cwd() / ".env", SKILL_DIR / ".env"):
        if candidate.is_file():
            load_dotenv(candidate, override=False)


def load_templates() -> dict[int, dict]:
    try:
        data = json.loads(TEMPLATES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read template pack at {TEMPLATES_FILE}: {exc}") from exc
    return {int(t["id"]): t for t in data["templates"]}


def get_template(templates: dict[int, dict], template_id) -> dict | None:
    if template_id in (None, ""):
        return None
    try:
        tid = int(str(template_id).strip())
    except ValueError:
        raise InputError(f"Template id must be a number from 1 to {len(templates)}, got {template_id!r}.")
    if tid not in templates:
        raise InputError(f"Unknown template {tid}. Run with --list-templates to see ids 1-{len(templates)}.")
    return templates[tid]


# --------------------------------------------------------------------------- prompts

def build_prompt(sender: str, offer: str, target: str, tone: str,
                 template: dict | None = None, message: str = "") -> str:
    """Build the prompt sent to the model.

    Without a template this is the original starter-kit prompt (subject, body,
    CTA and follow-up) plus one guard line against invented claims."""
    if template is None:
        return f"""You are a high-converting cold email and DM writer.

Write a cold outreach message based on the following:
- Sender: {sender}
- Offer: {offer}
- Target: {target}
- Tone: {tone}

Format:
Subject: [catchy subject line]
Body: [email under 120 words]
CTA: [clear call to action]
Follow-up: [message to send 1 day later]

{GUARDRAIL}"""

    parts = [
        "You are a high-converting cold email and DM writer.",
        "",
        f"Task: {template['prompt']}",
        "",
        "Use this context:",
        f"- Sender: {sender or 'not given'}",
        f"- Offer: {offer or 'not given'}",
        f"- Target: {target or 'not given'}",
        f"- Tone: {tone or 'not given'}",
    ]
    if message:
        parts += ["", "Message to work from:", '"""', message, '"""']
    parts += ["", KIND_FORMATS.get(template["kind"], KIND_FORMATS["message"]), "", GUARDRAIL]
    return "\n".join(parts)


def lead_to_target(row: dict) -> str:
    """Describe a lead for the prompt. The email address is never sent to the model."""
    explicit = clean(row.get("target"))
    name, role, company = clean(row.get("name")), clean(row.get("role")), clean(row.get("company"))
    industry, notes = clean(row.get("industry")), clean(row.get("notes"))
    who = name
    if role and company:
        who = f"{who}, {role} at {company}" if who else f"{role} at {company}"
    elif role or company:
        who = f"{who}, {role or company}" if who else (role or company)
    bits = [b for b in (explicit, who) if b]
    if industry:
        bits.append(f"industry: {industry}")
    if notes:
        bits.append(f"notes: {notes}")
    return "; ".join(bits)


SECTION_RE = re.compile(
    r"^[\s*#>_-]*(subject(?: line)?|body|cta|call to action|follow[- ]?up)[\s*_]*:[\s*_]*",
    re.IGNORECASE | re.MULTILINE,
)


def parse_sections(text: str) -> dict:
    """Split model output into subject/body/cta/follow_up. Missing parts stay empty."""
    out = {"subject": "", "body": "", "cta": "", "follow_up": ""}
    matches = list(SECTION_RE.finditer(text or ""))
    for i, m in enumerate(matches):
        label = m.group(1).lower()
        key = ("subject" if label.startswith("subject") else
               "body" if label == "body" else
               "cta" if label in ("cta", "call to action") else "follow_up")
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if not out[key]:
            out[key] = text[m.end():end].strip().strip("*").strip()
    return out


# --------------------------------------------------------------------------- model

KEY_VARS = ("LLM_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY")


def find_api_key() -> tuple[str | None, str | None]:
    """Return (variable name, key) for the first real key. Placeholders don't count."""
    for var in KEY_VARS:
        value = (os.getenv(var) or "").strip()
        if value and not value.lower().startswith(("your-", "your_", "<")):
            return var, value
    return None, None


class Generator:
    """Thin wrapper around an OpenAI-compatible chat completions endpoint."""

    def __init__(self, model: str, base_url: str, timeout: float, max_tokens: int):
        _, api_key = find_api_key()
        if not api_key:
            raise ConfigError(
                "No API key found. Set OPENROUTER_API_KEY in a .env file (see .env.example) "
                "or in the environment, or use --dry-run to print prompts without calling a model.")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ConfigError("The 'openai' package is not installed. Run: "
                              "python -m pip install -r requirements.txt") from exc
        self.model, self.max_tokens = model, max_tokens
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=2)

    def generate(self, prompt: str) -> str:
        import openai
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=self.max_tokens,
            )
        except openai.AuthenticationError:
            raise RuntimeError("Authentication failed: the API key was rejected. Check or rotate it.")
        except openai.PermissionDeniedError:
            raise RuntimeError("Permission denied by the provider (account, credits or region).")
        except openai.NotFoundError:
            raise RuntimeError(f"Model '{self.model}' was not found at this endpoint. Set LLM_MODEL "
                               "to an available model id.")
        except openai.RateLimitError:
            raise RuntimeError("Rate limited or out of credits after retries. Wait, add credits, "
                               "or switch model.")
        except openai.APITimeoutError:
            raise RuntimeError("The request timed out. Retry or raise --timeout.")
        except openai.APIConnectionError:
            raise RuntimeError("Could not reach the model endpoint. Check the network and LLM_BASE_URL.")
        except openai.APIStatusError as exc:
            raise RuntimeError(f"Provider returned HTTP {exc.status_code}.")
        choices = getattr(response, "choices", None) or []
        content = (choices[0].message.content or "").strip() if choices else ""
        if not content:
            raise RuntimeError("The model returned an empty response.")
        return content


# --------------------------------------------------------------------------- files

def read_suppression(path: Path) -> set[str]:
    """One email or domain per line, or a CSV with an 'email' or 'domain' column."""
    if not path.is_file():
        raise InputError(f"Suppression file not found: {path}")
    entries: set[str] = set()
    with path.open(newline="", encoding="utf-8-sig") as fh:
        first = fh.readline()
        fh.seek(0)
        header = [h.strip().lower() for h in first.split(",")]
        if "email" in header or "domain" in header:
            for row in csv.DictReader(fh):
                row = {str(k).strip().lower(): v for k, v in row.items() if k}
                for key in ("email", "domain"):
                    if clean(row.get(key)):
                        entries.add(clean(row[key]).lower().lstrip("@"))
        else:
            for line in fh:
                line = line.strip().lower().lstrip("@")
                if line and not line.startswith("#"):
                    entries.add(line)
    return entries


def is_suppressed(email: str, suppressed: set[str]) -> bool:
    email = email.lower()
    return bool(email) and (email in suppressed or email.rsplit("@", 1)[-1] in suppressed)


def read_leads(path: Path) -> tuple[list[str], list[dict]]:
    if not path.is_file():
        raise InputError(f"Leads file not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise InputError(f"{path} is empty or has no header row.")
        fields = [f.strip() for f in reader.fieldnames if f]
        rows = [{str(k).strip().lower(): (v or "") for k, v in r.items() if k} for r in reader]
    lowered = {f.lower() for f in fields}
    if not lowered & {"target", *LEAD_FIELDS[:3]}:
        raise InputError("Leads CSV needs at least one of these columns: target, name, role, company.")
    return fields, rows


def csv_safe(value: str) -> str:
    """Stop spreadsheet apps from running cell contents as formulas."""
    return "'" + value if value and value[0] in "=+-@\t\r" else value


class Writer:
    """Writes one row at a time so progress survives a crash."""

    def __init__(self, path: Path, fields: list[str], overwrite: bool):
        if path.exists() and not overwrite:
            raise InputError(f"{path} already exists. Choose another --out or pass --overwrite.")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.jsonl = path.suffix.lower() in (".jsonl", ".json")
        self.fh = path.open("w", newline="", encoding="utf-8")
        self.fields = fields
        if not self.jsonl:
            self.csv = csv.DictWriter(self.fh, fieldnames=fields, extrasaction="ignore")
            self.csv.writeheader()

    def write(self, row: dict) -> None:
        if self.jsonl:
            self.fh.write(json.dumps({k: row.get(k, "") for k in self.fields}, ensure_ascii=False) + "\n")
        else:
            self.csv.writerow({k: csv_safe(str(row.get(k, ""))) for k in self.fields})
        self.fh.flush()

    def close(self) -> None:
        self.fh.close()


# --------------------------------------------------------------------------- modes

def run_interactive(args, templates) -> int:
    """Original starter-kit flow: ask four questions, print one draft."""
    print("Cold Email Generator loaded\n")
    try:
        sender = input("Who are you? (e.g. A SaaS copywriter)\n> ")
        offer = input("What do you offer?\n> ")
        target = input("Who are you targeting?\n> ")
        tone = input("Preferred tone? (friendly, casual, corporate)\n> ")
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.", file=sys.stderr)
        return EXIT_INPUT
    args.sender, args.offer, args.target, args.tone = sender, offer, target, tone
    return run_single(args, templates, interactive=True)


def run_single(args, templates, interactive: bool = False) -> int:
    sender, offer, target = clean(args.sender), clean(args.offer), clean(args.target)
    tone = clean(args.tone) or "friendly"
    template = get_template(templates, args.template)
    message = load_message(args)
    if template and template["kind"] == "rewrite" and not message:
        raise InputError(f"Template {template['id']} rewrites an existing message. "
                         "Pass --message or --message-file.")
    if template is None and not (sender and offer and target):
        raise InputError("Sender, offer and target are all required (--sender, --offer, --target).")
    if template is not None and not (target or message):
        raise InputError("Give a --target (or a --message for rewrite templates).")

    prompt = build_prompt(sender, offer, target, tone, template, message)
    if args.dry_run:
        print(json.dumps({"prompt": prompt}, ensure_ascii=False) if args.json else prompt)
        return EXIT_OK

    generator = Generator(args.model, args.base_url, args.timeout, args.max_tokens)
    try:
        text = generator.generate(prompt)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_FAILED

    if args.json:
        result = {"template_id": template["id"] if template else None, "model": args.model,
                  **parse_sections(text), "raw": text}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif interactive:
        print("\nYour Cold Email Output:\n")
        print(text)
    else:
        print(text)
    return EXIT_OK


def load_message(args) -> str:
    if args.message_file:
        path = Path(args.message_file)
        if not path.is_file():
            raise InputError(f"Message file not found: {path}")
        return clean(path.read_text(encoding="utf-8"), MAX_MESSAGE_LEN)
    return clean(args.message, MAX_MESSAGE_LEN)


def run_batch(args, templates) -> int:
    in_fields, rows = read_leads(Path(args.leads))
    if args.limit and len(rows) > args.limit:
        print(f"Note: {len(rows)} rows found, processing the first {args.limit} (--limit).",
              file=sys.stderr)
        rows = rows[:args.limit]
    suppressed = read_suppression(Path(args.suppress)) if args.suppress else set()
    has_email = "email" in {f.lower() for f in in_fields}
    if suppressed and not has_email:
        print("Warning: --suppress was given but the leads CSV has no 'email' column, "
              "so nothing can be matched.", file=sys.stderr)
    message = load_message(args)
    default_template = get_template(templates, args.template)  # validate early

    out_fields = in_fields + [f for f in OUTPUT_FIELDS if f not in {x.lower() for x in in_fields}]
    if args.dry_run:
        out_fields.append("prompt")
    out_path = Path(args.out)
    if out_path.resolve() == Path(args.leads).resolve():
        raise InputError("--out must not be the leads file.")
    generator = None if args.dry_run else Generator(args.model, args.base_url, args.timeout,
                                                    args.max_tokens)
    writer = Writer(out_path, out_fields, args.overwrite)
    counts = {"ok": 0, "dry_run": 0, "error": 0, "suppressed": 0, "duplicate": 0}
    seen: set[str] = set()
    try:
        for i, row in enumerate(rows, start=1):
            out = {f: row.get(f.lower(), "") for f in in_fields}
            email = clean(row.get("email")).lower()
            status, error = "", ""
            template = None
            try:
                if is_suppressed(email, suppressed):
                    status = "suppressed"
                elif email and email in seen:
                    status = "duplicate"
                else:
                    if email:
                        seen.add(email)
                    template = get_template(templates, row.get("template")) or default_template
                    sender = clean(row.get("sender")) or clean(args.sender)
                    offer = clean(row.get("offer")) or clean(args.offer)
                    tone = clean(row.get("tone")) or clean(args.tone) or "friendly"
                    target = lead_to_target(row)
                    if not target:
                        raise InputError("row has no name, role, company or target")
                    if not (sender and offer) and template is None:
                        raise InputError("sender and offer are required (CLI or CSV columns)")
                    if template and template["kind"] == "rewrite" and not message:
                        raise InputError(f"template {template['id']} needs --message")
                    prompt = build_prompt(sender, offer, target, tone, template, message)
                    if args.dry_run:
                        status, out["prompt"] = "dry_run", prompt
                    else:
                        text = generator.generate(prompt)
                        status = "ok"
                        out.update(parse_sections(text))
                        out["raw"] = text
            except (InputError, RuntimeError) as exc:
                status, error = "error", str(exc)
            out.update({"status": status, "error": error,
                        "template_id": template["id"] if template else ""})
            writer.write(out)
            counts[status] += 1
            # Progress shows row numbers only, never lead details.
            print(f"[{i}/{len(rows)}] {status}" + (f": {error}" if error else ""), file=sys.stderr)
    finally:
        writer.close()

    summary = ", ".join(f"{k}={v}" for k, v in counts.items() if v)
    print(f"Done: {summary or 'no rows'}. Drafts written to {out_path}", file=sys.stderr)
    return EXIT_FAILED if counts["error"] else EXIT_OK


def list_templates(templates, as_json: bool) -> int:
    if as_json:
        print(json.dumps(list(templates.values()), ensure_ascii=False, indent=2))
    else:
        for t in templates.values():
            print(f"{t['id']:>2}  [{t['kind']}]  {t['prompt']}")
    return EXIT_OK


def check_config(args) -> int:
    key_var, _ = find_api_key()
    try:
        import openai
        openai_status = f"installed ({openai.__version__})"
    except ImportError:
        openai_status = "MISSING - run: python -m pip install -r requirements.txt"
    print(f"API key:     {'found in ' + key_var if key_var else 'MISSING'}")
    print(f"Model:       {args.model}")
    print(f"Endpoint:    {args.base_url}")
    print(f"openai pkg:  {openai_status}")
    print(f"Templates:   {len(load_templates())} loaded from {TEMPLATES_FILE.name}")
    return EXIT_OK if key_var and "MISSING" not in openai_status else EXIT_CONFIG


# --------------------------------------------------------------------------- cli

def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Generate personalised cold email drafts. Never sends email.",
        epilog="Run with no arguments for the original interactive mode.")
    p.add_argument("--sender", help="Who is sending, e.g. 'A SaaS copywriter'")
    p.add_argument("--offer", help="What you offer")
    p.add_argument("--target", help="Who you are targeting (single mode)")
    p.add_argument("--tone", help="friendly, casual, corporate, ... (default friendly)")
    p.add_argument("--template", help="Template id 1-25 from the prompt pack")
    p.add_argument("--message", help="Existing message for rewrite templates (3, 8)")
    p.add_argument("--message-file", help="Read the existing message from a file")
    p.add_argument("--leads", help="CSV of leads for batch mode")
    p.add_argument("--out", default="drafts.csv", help="Batch output file, .csv or .jsonl "
                   "(default drafts.csv)")
    p.add_argument("--suppress", help="Do-not-contact list: emails or domains, one per line or CSV")
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                   help=f"Max rows per batch run (default {DEFAULT_LIMIT}, 0 = no limit)")
    p.add_argument("--overwrite", action="store_true", help="Allow replacing an existing --out file")
    p.add_argument("--dry-run", action="store_true", help="Build prompts only; no API call, no key needed")
    p.add_argument("--json", action="store_true", help="JSON output (single mode / list-templates)")
    p.add_argument("--list-templates", action="store_true", help="Show the 25 prompt templates")
    p.add_argument("--check", action="store_true", help="Check configuration without calling the API")
    p.add_argument("--model", default=None, help=f"Model id (env LLM_MODEL, default {DEFAULT_MODEL})")
    p.add_argument("--base-url", default=None, help="OpenAI-compatible endpoint (env LLM_BASE_URL)")
    p.add_argument("--timeout", type=float, default=60.0, help="Seconds per request (default 60)")
    p.add_argument("--max-tokens", type=int, default=None, help="Max output tokens (env LLM_MAX_TOKENS)")
    args = p.parse_args(argv)
    args.model = args.model or os.getenv("LLM_MODEL") or DEFAULT_MODEL
    args.base_url = args.base_url or os.getenv("LLM_BASE_URL") or DEFAULT_BASE_URL
    try:
        args.max_tokens = args.max_tokens or int(os.getenv("LLM_MAX_TOKENS") or DEFAULT_MAX_TOKENS)
    except ValueError:
        p.error("LLM_MAX_TOKENS must be a whole number")
    if args.limit < 0 or args.max_tokens <= 0 or args.timeout <= 0:
        p.error("--limit must be >= 0; --max-tokens and --timeout must be > 0")
    return args


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    load_env()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    try:
        templates = load_templates()
        if args.list_templates:
            return list_templates(templates, args.json)
        if args.check:
            return check_config(args)
        if args.leads:
            return run_batch(args, templates)
        if not argv:
            return run_interactive(args, templates)
        return run_single(args, templates)
    except InputError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return EXIT_INPUT
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
