# Responsible B2B outreach

This is a practical checklist, not legal advice. The sender is responsible for complying with the
law where they and their recipients are. When in doubt, the user should check with a lawyer.

## What the skill does for you

- Writes drafts only. It never sends, so a human reviews every message.
- Skips anyone on a suppression list (`--suppress`), matched by exact email or whole domain.
- De-duplicates leads by email within a run.
- Never sends email addresses to the model. The model sees only the prospect description.
- Tells the model not to invent results, clients, statistics or personal details.

## What the sender must do

**Every message**
- Use a truthful From name, reply-to address and subject line. Don't use "Re:" or "Fwd:" tricks.
- Identify the sender and business, and include a valid physical postal address.
- Offer a clear way to opt out (a reply-to-unsubscribe line at minimum; a link for volume
  sending), and honour opt-outs promptly. CAN-SPAM and CASL allow at most 10 business days.
- Add every opt-out, bounce and complaint to the suppression file, and pass it on every future
  run, follow-ups included.

**Lists**
- Business contacts in their professional role only. Don't use personal addresses.
- Only lawfully obtained data. Never use scraped lists that ban it, or bought lists without
  provenance.
- Keep notes factual and relevant to the person's job. Don't use sensitive personal data.

## Main regimes at a glance

| Region | Rule of thumb for B2B cold email |
|---|---|
| United States: CAN-SPAM | No prior consent needed, but every rule above applies. Penalties run to tens of thousands of dollars per email. |
| UK: PECR + UK GDPR | Allowed to corporate addresses (not sole traders or partnerships) under legitimate interests. Say where you got the data, honour objections, and keep data to the minimum. |
| EU: GDPR + national ePrivacy laws | Varies by country. Some, such as Germany, effectively require prior consent even for B2B. Check the recipient's country. |
| Canada: CASL | Consent required. Implied consent can come from a conspicuously published business address with no "no solicitations" notice, if the message is relevant to the person's role. |
| Australia: Spam Act | Consent required (express, or inferred, for example from a conspicuously published address). Sender ID and unsubscribe are mandatory. |

## Deliverability (Gmail / Yahoo / Outlook sender rules)

Volume senders need SPF, DKIM and DMARC on the sending domain, one-click unsubscribe headers,
and a spam-complaint rate kept well below 0.3%. Send in small, steady volumes from a warmed-up
domain. Use a separate domain for outreach if possible.

## Agent rules

- Don't send, schedule or hand drafts to a sending tool without the user's explicit, specific
  confirmation.
- If the user asks you to target consumers, buy or scrape personal data, hide the sender's
  identity, or remove the opt-out, decline that part and explain why.
