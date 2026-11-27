# Configuration

## Environment variables

Set these in `.env` (see `.env.example`) or in the shell. Shell values win.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `OPENROUTER_API_KEY` | yes, for live generation | none | Key for the default endpoint |
| `LLM_API_KEY` | no | none | Key for any other endpoint; checked before `OPENROUTER_API_KEY` |
| `OPENAI_API_KEY` | no | none | Legacy fallback. The original starter kit stored its OpenRouter key under this name. |
| `LLM_MODEL` | no | `mistralai/mistral-small-3.2-24b-instruct` | Model id |
| `LLM_BASE_URL` | no | `https://openrouter.ai/api/v1` | Any OpenAI-compatible chat completions endpoint |
| `LLM_MAX_TOKENS` | no | `700` | Output token cap per draft (cost control) |

Key lookup order: `LLM_API_KEY`, then `OPENROUTER_API_KEY`, then `OPENAI_API_KEY`.

## Models and providers

- **Default:** `mistralai/mistral-small-3.2-24b-instruct` on OpenRouter. It's cheap (well under
  $0.001 per draft at Nov 2026 list prices) and the closest current successor to the original
  kit's `mistralai/mistral-7b-instruct`, which OpenRouter no longer lists.
- **Free models:** OpenRouter lists models with a `:free` suffix. Set `LLM_MODEL` to one. Free
  models are rate-limited and change often, so check https://openrouter.ai/models.
- **OpenAI directly:** `LLM_BASE_URL=https://api.openai.com/v1`, `LLM_API_KEY=<OpenAI key>`,
  `LLM_MODEL=<an OpenAI chat model id>`.
- **Local models:** any server that speaks the OpenAI chat completions API (for example Ollama at
  `http://localhost:11434/v1`). Set `LLM_API_KEY` to any non-empty value if the server ignores it.

## Command-line flags

| Flag | Mode | Notes |
|---|---|---|
| *(none)* | interactive | Original starter-kit flow: four questions, one draft |
| `--sender`, `--offer`, `--target`, `--tone` | single | All three of sender/offer/target are required without a template. Tone defaults to `friendly`. |
| `--leads FILE.csv` | batch | Switches to batch mode |
| `--out FILE` | batch | `.csv` (default `drafts.csv`) or `.jsonl` / `.json` (JSON Lines) |
| `--suppress FILE` | batch | Emails or domains, one per line (`#` comments allowed), or a CSV with an `email`/`domain` column |
| `--limit N` | batch | Default 100; `0` = no limit |
| `--overwrite` | batch | Allow replacing an existing output file |
| `--template ID` | both | 1-25, see `--list-templates` |
| `--message`, `--message-file` | both | Existing text for rewrite templates (3, 8). Capped at 4,000 characters. |
| `--dry-run` | both | Build prompts only; no key, no network, no cost |
| `--json` | single, list | JSON output |
| `--list-templates` | - | Print the template pack |
| `--check` | - | Report key/package/model status; no network call |
| `--model`, `--base-url`, `--max-tokens` | both | Override the env vars for one run |
| `--timeout SECONDS` | both | Per request, default 60. Failed requests retry twice automatically. |

Text inputs are cleaned (control characters removed, whitespace collapsed) and capped at 500
characters per field.

## Exit codes

`0` success · `1` one or more generations failed · `2` invalid input · `3` missing key or package.
