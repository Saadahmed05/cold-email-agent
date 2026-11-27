# Workflow

## End-to-end campaign

1. **Collect inputs.** Sender (who is writing), offer (what is being offered), tone, and either one
   prospect description or a lead CSV. Ask for the user's do-not-contact list if they have one.
2. **Check the list.** B2B contacts only, from a lawful source (see `compliance.md`). Remove anyone
   who has opted out.
3. **Dry run.** `--dry-run` on the CSV. Show the user one prompt and the row count.
4. **Generate.** Run without `--dry-run` once the user agrees. Check the exit code and `status` column.
5. **Review.** The user (or you, on request) edits drafts: check facts, personalise, remove anything
   that could mislead.
6. **Send outside this skill.** The user sends from their own mail client or email service, with an
   unsubscribe option and their physical address (see `compliance.md`). This skill doesn't send.
7. **Follow up.** Use the `follow_up` column from the default format, or templates 2, 12, 13 or 25
   for a separate follow-up run. Re-run with the updated suppression list first.

## Lead CSV format

UTF-8 (BOM allowed), comma-separated, header row required. Column names are case-insensitive.

| Column | Required | Used for |
|---|---|---|
| `name` | one of these four | Prospect description |
| `role` | one of these four | Prospect description ("role at company") |
| `company` | one of these four | Prospect description |
| `target` | one of these four | Free-text prospect description, used as given |
| `industry` | no | Added to the description |
| `notes` | no | Personalisation hooks (recent news, mutual context). Keep factual. |
| `email` | no | De-duplication and suppression only. **Never sent to the model.** |
| `sender`, `offer`, `tone`, `template` | no | Per-row overrides of the CLI values |

Other columns are copied to the output unchanged. Example: `assets/sample_leads.csv`.

The prospect description the model sees looks like:
`Jordan Lee, Head of Marketing at Brightline Analytics; industry: B2B SaaS; notes: Recently launched a self-serve plan`

## Output columns (batch)

All input columns, then:

| Column | Content |
|---|---|
| `status` | `ok`, `dry_run`, `error`, `suppressed`, `duplicate` |
| `template_id` | Template used, blank for the default prompt |
| `subject`, `body`, `cta`, `follow_up` | Parsed from labelled model output; blank if absent |
| `raw` | Full model output |
| `error` | Reason when `status=error` |
| `prompt` | Only with `--dry-run`: the exact prompt to send |

Rows are written as they finish, so a crash keeps completed rows. Progress lines on stderr show
row numbers only, never lead details.

## Template output formats

With `--template`, the prompt is: role line, `Task: <template prompt>`, the four context lines
(sender, offer, target, tone), the optional message to work from, then the format line for the
template's kind:

| Kind | Format instruction |
|---|---|
| `email` | `Subject: [subject line]` / `Body: [email under 120 words]` |
| `follow_up` | `Subject: [subject line]` / `Body: [follow-up email under 80 words]` |
| `message` | Return only the message text |
| `dm` | Return only the DM text, under 60 words |
| `subject_line` | 5 options, one per line |
| `cta` | 3 options, one per line |
| `rewrite` | Return only the rewritten message (needs `--message` / `--message-file`) |

Every prompt ends with the no-invented-claims line. For agent-native drafting (Mode B), build the
same prompt by hand and follow it.
