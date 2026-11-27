---
name: cold-email-agent
description: Generates personalised B2B cold email drafts (subject, body, CTA and a follow-up) for a single prospect or a CSV of leads, using a built-in pack of 25 outreach prompt templates for emails, follow-ups, DMs, subject lines, CTAs and rewrites. Use it when the user wants cold outreach copy written, a lead list turned into draft emails, or an existing pitch rewritten. It writes drafts for human review and never sends email.
---

# Cold Email Agent

Turns a sender, an offer and a prospect (or a CSV of prospects) into ready-to-review cold
outreach drafts. Generation runs through `scripts/main.py` against an OpenAI-compatible
endpoint (OpenRouter by default). When the script can't run, you write the drafts yourself
from the same prompts (see "Mode B").

## Hard rules

1. **Never send email.** This skill only writes drafts. Don't send, schedule or queue any
   message with another tool unless the user explicitly asks you to send specific drafts to
   specific recipients and confirms. Even then, check the compliance points in
   `references/compliance.md` first.
2. **Don't invent claims.** Drafts must not contain results, clients, statistics or personal
   details the user didn't give you. If a draft does, edit it out or flag it.
3. **Respect the suppression list.** If the user has a do-not-contact or unsubscribe list,
   pass it with `--suppress`. Never draft for anyone on it.
4. **Protect lead data.** Don't paste lead lists into chat summaries, logs or third-party
   tools beyond what the task needs. Output files stay on the user's machine.
5. **No secrets in output.** Never print, echo or commit the API key or `.env`.

## Choose a mode

- **Mode A: script (preferred).** You can run Python 3.10+ on the user's machine and they have
  an API key (or want to add one). Live generation costs a fraction of a cent per draft on
  the default model, billed by their provider.
- **Mode B: agent-native (no key, no install).** You can't run local scripts, or the user has
  no API key. Use `--dry-run` if Python is available, or build the prompt yourself from the
  template below and `assets/templates.json`. Then write each draft with your own model,
  following the prompt exactly.

## Mode A: setup (once)

Run from the skill folder (the folder that contains this file):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
```

Ask the user to put their key in `.env` (`OPENROUTER_API_KEY=...`). Don't ask them to paste
the key into chat. Then verify the setup without spending credits:

```bash
python scripts/main.py --check
```

Exit code 0 means ready. Exit code 3 means a missing key or package, and the output says
which. Full detail: `references/setup.md` and `references/configuration.md`.

## Mode A: commands

Before any run that costs money, tell the user how many drafts will be generated. For batches
over about 20 rows, run `--dry-run` first and show one prompt.

**One prospect** (prints Subject / Body / CTA / Follow-up):

```bash
python scripts/main.py --sender "Freelance SaaS copywriter" \
  --offer "Landing page rewrites that lift trial signups" \
  --target "Head of Growth at a Series A B2B SaaS company" --tone friendly
```

Add `--json` for machine-readable output: `subject`, `body`, `cta`, `follow_up` and `raw`.

**A CSV of leads** (writes one row per lead):

```bash
python scripts/main.py --leads leads.csv --sender "..." --offer "..." \
  --suppress suppression.txt --out drafts.csv
```

- Lead columns: at least one of `name`, `role`, `company`, `target`. Optional: `industry`,
  `notes`, `email`, and per-row overrides `sender`, `offer`, `tone`, `template`.
- `email` is used only for de-duplication and suppression. It is never sent to the model.
- Output keeps every input column and adds `status`, `template_id`, `subject`, `body`, `cta`,
  `follow_up`, `raw` and `error`. Use a `.jsonl` extension for JSON Lines.
- Safety defaults: refuses to overwrite `--out` without `--overwrite`, and processes at most
  100 rows unless `--limit` says otherwise (`0` means no limit).
- Try it on `assets/sample_leads.csv` with `assets/sample_suppression.txt`.

**Prompt templates** (the 25-prompt pack):

```bash
python scripts/main.py --list-templates
python scripts/main.py --template 2 --sender "..." --offer "..." --target "..."   # follow-up
python scripts/main.py --template 8 --message-file draft.txt --target "..."        # less salesy
```

Template kinds: `email` and `follow_up` (Subject/Body), `message`, `dm`, `subject_line`
(5 options), `cta` (3 options), and `rewrite`. Templates 3 and 8 are rewrites and need
`--message` or `--message-file`. A template replaces the default 4-part format, so pick one
whose task matches the user's offer, or use no template for a general email.

**Original interactive mode:** `python scripts/main.py` with no arguments asks four questions,
like the original starter kit.

## Mode B: agent-native drafting

1. With Python available, run the same command plus `--dry-run`. Single mode prints the
   prompt, and batch mode writes a `prompt` column with `status=dry_run`. Duplicates and
   suppressed leads are already removed. Answer each prompt yourself.
2. Without Python, build the default prompt for each prospect yourself:

```
You are a high-converting cold email and DM writer.

Write a cold outreach message based on the following:
- Sender: {sender}
- Offer: {offer}
- Target: {prospect description: name, role at company; industry; notes. Never the email address}
- Tone: {tone, default friendly}

Format:
Subject: [catchy subject line]
Body: [email under 120 words]
CTA: [clear call to action]
Follow-up: [message to send 1 day later]

Do not invent facts, statistics, client names, results or personal details that are not given above.
```

   For a template, read its `prompt` and `kind` from `assets/templates.json` and use the
   formats in `references/workflow.md`. Apply the suppression and de-duplication rules
   yourself.

## Reading results

- Single mode prints the draft, or JSON with `--json`. Exit code 0 means success.
- Batch `status` values: `ok`, `dry_run`, `error` (reason in `error`; other rows still
  run), `suppressed`, `duplicate`. Exit code 1 means at least one row failed. Re-run only
  the failed rows by filtering the CSV.
- `subject`, `body`, `cta` and `follow_up` are parsed from the model's labelled output. If a
  model ignores the labels, those fields stay empty and the full text is in `raw`.
- In CSV output, cells starting with `= + - @` get a leading `'` so spreadsheets don't run
  them as formulas. Remove it before pasting into an email tool.
- Present drafts as drafts. Point out anything the user should personalise or fact-check
  before sending.

## Errors

| Exit / message | Meaning | Action |
|---|---|---|
| 2 `Input error` | Missing or invalid argument, file or template id | Fix the input. The message names the problem. |
| 3 `Configuration error` | No API key or `openai` not installed | Add the key to `.env` or install requirements. Mode B also works. |
| 1 `Authentication failed` | Key rejected | The user must rotate or fix the key. |
| 1 `Model ... not found` | Model id retired or misspelled | Set `LLM_MODEL` to a current id. |
| 1 `Rate limited or out of credits` | Provider quota | Wait, add credits, or switch model. |

More: `references/troubleshooting.md`.

## External services and Agensi tools

- The only external service is the LLM endpoint (`LLM_BASE_URL`, default
  `https://openrouter.ai/api/v1`), called with the user's own key. The script makes no
  other network calls. No email provider, CRM or database is used.
- This skill doesn't find or enrich leads. If your environment provides lead-search or
  enrichment tools (through Agensi or otherwise), you may use them only when the user asks,
  and only for B2B contacts. Write their results to a CSV with the columns above and run
  batch mode. Don't assume any particular tool exists. Without one, ask the user for a lead
  CSV. Tool calls billed to the user's account need their approval first.
- Details: `references/architecture.md`.

## Reference files

- `references/setup.md`: install and verify on Windows, macOS and Linux
- `references/configuration.md`: environment variables, flags, models and endpoints
- `references/workflow.md`: end-to-end campaign workflow, CSV format, template formats
- `references/architecture.md`: how the script works, data flow, integrations
- `references/compliance.md`: CAN-SPAM, GDPR/PECR, CASL, unsubscribes, suppression
- `references/troubleshooting.md`: common problems and fixes
