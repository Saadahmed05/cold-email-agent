# 🚀 Cold Email AI Agent

Generates personalised cold outreach emails with GPT-style language models and prompt engineering.
This repository contains two things:

| | What | Where |
|---|---|---|
| 1 | **The original Cold Email Agent Starter Kit**: interactive Python generator, 25-prompt pack and Quick Start guide | `Cold_Email_Agent_Starter_Kit.zip` |
| 2 | **The `cold-email-agent` AI agent skill**: the same generator packaged for Claude Code, Codex, Cursor and the Agensi marketplace, with batch lead processing, templates and safety controls | `skills/cold-email-agent/` · `dist/cold-email-agent-agensi.zip` |

---

## 1. The original starter kit

`Cold_Email_Agent_Starter_Kit.zip` is kept unchanged. It contains:

- `main.py`: asks who you are, what you offer, who you target and your tone, then generates a
  cold email (subject, body, CTA and a next-day follow-up) through OpenRouter.
- `25 GPT PROMPTS.docx`: 25 prompts for cold emails, follow-ups, DMs, subject lines and CTAs.
- `Quick Start Guide.pdf`, `requirements.txt` (`openai`, `python-dotenv`) and a cover image.

> ⚠️ **Use the skill instead of the ZIP's `main.py`.** The original script's default model
> (`mistralai/mistral-7b-instruct`) is no longer listed on OpenRouter, and the ZIP includes an
> API key that must be treated as revoked. The skill fixes both.

## 2. The `cold-email-agent` skill

An [Agent Skill](https://agensi.io) folder (`SKILL.md` plus scripts and references) that lets an AI
coding agent run the generator end to end.

**Features**
- 🔹 Personalised drafts for one prospect or a CSV of leads (subject, body, CTA, follow-up)
- 🔹 The 25-prompt pack as selectable templates (emails, follow-ups, DMs, subject lines, CTAs, rewrites)
- 🔹 Original interactive mode preserved (`python scripts/main.py`)
- 🔹 Any OpenAI-compatible model (OpenRouter by default, OpenAI, local Ollama), or the agent's own model with no key
- 🔹 Suppression list, de-duplication, overwrite protection, row limits, and CSV formula-injection guard
- 🔹 Lead email addresses are never sent to the model. **Never sends email.** Drafts are for human review.

**Quick start**

```bash
cd skills/cold-email-agent
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env                                  # add your OPENROUTER_API_KEY
python scripts/main.py --check
python scripts/main.py --sender "Freelance SaaS copywriter" --offer "Landing page rewrites" \
  --target "Head of Growth at a B2B SaaS startup"
python scripts/main.py --leads assets/sample_leads.csv --suppress assets/sample_suppression.txt \
  --sender "Freelance SaaS copywriter" --offer "Landing page rewrites" --out drafts.csv
```

Full instructions: [`skills/cold-email-agent/SKILL.md`](skills/cold-email-agent/SKILL.md) and
[`skills/cold-email-agent/references/`](skills/cold-email-agent/references/).

**Use it in an agent**
- *Claude Code:* copy `skills/cold-email-agent` to `~/.claude/skills/cold-email-agent` (or a
  project's `.claude/skills/`).
- *Other agents:* point the agent at `SKILL.md`.
- *Agensi:* upload `dist/cold-email-agent-agensi.zip` (SKILL.md is at the ZIP root).

## Repository layout

```
Cold_Email_Agent_Starter_Kit.zip   original kit (unchanged)
skills/cold-email-agent/           the skill: SKILL.md, README, LICENSE, scripts/, references/, assets/
tests/test_main.py                 offline tests (stub model server, no API spend)
tools/package_skill.py             validates the skill and builds the Agensi ZIP
dist/cold-email-agent-agensi.zip   ready-to-upload package
```

## Development

```bash
python -m pip install -r skills/cold-email-agent/requirements.txt
python -m unittest discover -s tests -v      # offline; never calls a real model
python tools/package_skill.py                # validate + rebuild dist/cold-email-agent-agensi.zip
```

The package script checks frontmatter, referenced paths, an allowlist of files, binary files and
secrets, and produces a byte-for-byte reproducible ZIP. Use `--nested` for a variant with
everything inside one `cold-email-agent/` folder.

## 🔮 Future improvements
- 📊 Analytics dashboard (open rates, CTR, etc.)
- 📬 CRM integrations (HubSpot, Salesforce)
- 🧠 Smart lead scoring
- 🌍 Multi-language email generation

## 📜 License

MIT. See [`skills/cold-email-agent/LICENSE`](skills/cold-email-agent/LICENSE).

## 👨‍💻 Author

Saad Khazi Ahmed

📧 saadkhaziahmed2005@gmail.com
🔗 LinkedIn: https://www.linkedin.com/in/saadahmed05
💻 GitHub: https://github.com/Saadahmed05
