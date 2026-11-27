# Troubleshooting

Start with `python scripts/main.py --check`. It reports the key, package, model and endpoint
without making an API call.

| Symptom | Cause | Fix |
|---|---|---|
| `Configuration error: No API key found` (exit 3) | No key in the environment or `.env` | Put `OPENROUTER_API_KEY=...` in `.env` in the working directory or skill folder. Or use `--dry-run` (Mode B). |
| `The 'openai' package is not installed` (exit 3) | Requirements not installed in the active Python | Activate the venv, then `python -m pip install -r requirements.txt` |
| `Authentication failed` | Key wrong, revoked or for another provider | Create a new key. If `LLM_BASE_URL` isn't OpenRouter, put that provider's key in `LLM_API_KEY`. |
| `Model '...' was not found` | Model retired or misspelled | Pick a current id from https://openrouter.ai/models and set `LLM_MODEL` |
| `Rate limited or out of credits` | Free-model limits or empty balance | Wait and retry, add credits, or switch to a paid model |
| `Permission denied by the provider` | Account restriction, moderation or region | Check the provider dashboard, or try another model |
| `Could not reach the model endpoint` | Offline, proxy or firewall, or a bad `LLM_BASE_URL` | Check the network and URL (it must end in `/v1` for OpenRouter and OpenAI) |
| `request timed out` | Slow model | `--timeout 120`, or choose a faster model |
| `Input error: ... already exists` | Safety check on `--out` | Pick a new file name or add `--overwrite` |
| `Leads CSV needs at least one of these columns` | Header row missing or misnamed | Add a header with `name`, `role`, `company` or `target` |
| Rows with `status=error`, `row has no name...` | Blank lead row | Fill the row in or delete it |
| `--suppress was given but ... no 'email' column` | Suppression can't match | Add an `email` column to the leads CSV |
| `subject`/`body` columns empty but `raw` filled | Model ignored the labels | Use `raw`, or switch to a stronger model |
| Drafts start with `'` in a spreadsheet | Formula-injection protection | Remove the leading `'` before sending |
| Garbled characters on Windows | Console code page | Write to a file with `--out` / `--json`, or run `chcp 65001` |
| Only 100 rows processed | Default `--limit` | `--limit 500`, or `--limit 0` for no cap |

Re-running a batch regenerates every row. To retry only the failures, filter the output for
`status=error`, save those rows as a new CSV and run again.
