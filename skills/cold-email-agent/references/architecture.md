# Architecture

## Origin

Packaged from the **Cold Email Agent Starter Kit** (`Cold_Email_Agent_Starter_Kit.zip` in the
source repository). The kit contained:

- `main.py`: an interactive CLI. It asked for sender, offer, target and tone, built one prompt
  and called `mistralai/mistral-7b-instruct` through OpenRouter with the `openai` client. It
  printed a Subject / Body / CTA / Follow-up draft.
- `25 GPT PROMPTS.docx`: a 25-prompt pack for emails, follow-ups, DMs, subject lines and CTAs.
- `requirements.txt` (`openai`, `python-dotenv`), a Quick Start PDF and a cover image.

The kit had no lead import, sending, database or web front end. This skill keeps the original
prompt and interactive flow and adds what an agent needs to use it reliably.

## Components

```
SKILL.md                 instructions for the agent
scripts/main.py          the whole program (single file, standard library + openai + python-dotenv)
assets/templates.json    the 25-prompt pack as data (id, kind, prompt)
assets/sample_*.{csv,txt} safe fictional test data
references/*.md          detail loaded only when needed
```

## Data flow

```
CLI args / interactive answers / lead CSV
        |
        v
clean + validate  -->  suppression + de-dup (by email, locally)
        |
        v
build_prompt()  (default original prompt, or template + kind format) + no-invented-claims line
        |
        +-- --dry-run --> print / write prompt (no network)
        |
        v
OpenAI-compatible POST /chat/completions  (LLM_BASE_URL, user's key; 2 automatic retries)
        |
        v
parse_sections() --> stdout (single) or CSV/JSONL row-by-row (batch)
```

## External dependencies

| Dependency | Where it runs | Required | Replaceable |
|---|---|---|---|
| Python 3.10+ | User's machine | Mode A only | - |
| `openai` Python package | User's machine | Live generation | Any OpenAI-compatible client works; the script uses the official one |
| LLM endpoint (OpenRouter default) | Provider's cloud | Live generation | Yes: any OpenAI-compatible endpoint via `LLM_BASE_URL`, or the host agent's own model (Mode B) |

There are no other network calls, telemetry, email providers, CRMs or databases.

## Agensi and other tool platforms

- This skill has **its own** model integration: the user's OpenRouter (or other) key. Agensi
  doesn't supply that key, and nothing in the skill calls an Agensi API.
- In Agensi-connected or other agents without local execution, Mode B uses the host agent's own
  model, so no key or install is needed.
- **Lead sourcing and enrichment are out of scope** for the script. If the host agent has
  lead-search or enrichment tools, it can gather B2B leads and write them to the CSV format in
  `workflow.md`. Those tools are optional and not named here, because availability varies by
  platform and account, and any per-call charges are billed separately by the platform. Without
  them, the user supplies the CSV.
- Sending email, if the user wants it, belongs in the user's own email service with unsubscribe
  handling. It's deliberately not part of this skill.
