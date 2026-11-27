# Setup

The script runs **on the user's own machine** (or wherever the agent can run Python). Nothing
is hosted. Requirements: Python 3.10 or newer, internet access to the LLM endpoint, and an API
key for that endpoint. Dry-run and `--list-templates` need only the Python standard library.

## Install

Run all commands from the skill folder (the folder containing `SKILL.md`).

```bash
python -m venv .venv
```

| OS | Activate |
|---|---|
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |
| Windows (cmd) | `.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
python -m pip install -r requirements.txt
```

This installs `openai` (client for any OpenAI-compatible API) and `python-dotenv` (reads `.env`).
Nothing is installed globally when the venv is active.

## Add the API key

1. Create a key at https://openrouter.ai/keys (or use another OpenAI-compatible provider, see
   `configuration.md`).
2. Copy `.env.example` to `.env` and replace the placeholder:
   `OPENROUTER_API_KEY=sk-or-...`
3. `.env` is read from the current working directory first, then the skill folder. Variables
   already set in the shell take priority.

Never commit `.env` or paste the key into chat or tickets.

## Verify

```bash
python scripts/main.py --check          # config only, no API call
python scripts/main.py --sender "Test" --offer "Test offer" --target "Test prospect" --dry-run
```

`--check` exits with 0 when the key and package are present. Make one live call only once the user
is happy to spend a fraction of a cent:

```bash
python scripts/main.py --sender "Freelance copywriter" --offer "Website copy" --target "Local dentist"
```
