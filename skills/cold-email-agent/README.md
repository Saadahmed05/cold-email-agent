# Cold Email Agent: AI agent skill

Personalised B2B cold email drafts from a one-line brief or a CSV of leads. Works with Claude Code,
Codex, Cursor and other agents that read `SKILL.md`.

## What you get

- **One prospect or a whole list.** A subject, body, CTA and follow-up for each lead, written to
  CSV or JSON Lines.
- **The 25-prompt outreach pack** as selectable templates: cold emails, follow-ups, Twitter/LinkedIn
  DMs, subject lines, CTAs, and "make this less salesy" rewrites.
- **Safe by default.** Drafts only, never sends. Suppression list and de-duplication built in.
  Lead email addresses are never sent to the model. Won't overwrite files.
- **Bring your own model.** Uses OpenRouter by default, or any OpenAI-compatible endpoint
  (OpenAI, local Ollama). No key? Your agent can write the drafts itself from the same prompts.
- **One readable Python file.** Two dependencies (`openai`, `python-dotenv`), no framework,
  no database.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env                                  # then add your OPENROUTER_API_KEY
python scripts/main.py --check
python scripts/main.py --leads assets/sample_leads.csv --suppress assets/sample_suppression.txt \
  --sender "Freelance SaaS copywriter" --offer "Landing page rewrites" --out drafts.csv
```

Or just ask your agent: *"Use the cold-email-agent skill to write drafts for leads.csv. I'm a
freelance copywriter offering landing page rewrites."*

## Requirements

- Python 3.10+ on your machine (not needed for agent-native mode)
- An API key for OpenRouter or another OpenAI-compatible provider, for script mode. You pay
  your provider directly. The default model costs well under $0.001 per draft.

Lead sourcing and email sending aren't included. Bring your own lead CSV, and send reviewed
drafts from your own email tool with an unsubscribe option (see `references/compliance.md`).

## Documentation

`SKILL.md` (agent instructions) · `references/setup.md` · `references/configuration.md` ·
`references/workflow.md` · `references/architecture.md` · `references/compliance.md` ·
`references/troubleshooting.md`

## License

MIT. See `LICENSE`.
