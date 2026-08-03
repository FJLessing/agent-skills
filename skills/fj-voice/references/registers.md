# Register model

## Why registers are deltas, not four separate profiles

A register block in `fj-voice-profile.md` only ever states what differs from the
invariant core. If a register restated a core value ("contractions: 4.1/100 words")
instead of expressing it as a delta ("core × 1.6"), the two would drift out of sync on
the next refresh, and the skill would end up with four conflicting answers to "what's
FJ's contraction rate." Deltas keep a single source of truth for anything shared.

## The author test comes before register selection

Register selection only matters once you've established the text ships as FJ, in his
own voice. Ask first: **does this represent Brave-the-brand, or FJ-the-person?**

| Signal | Hand off to |
|---|---|
| Client-facing marketing copy, a landing page, a product description | `copywriting` / `copy-editing` |
| A Scope of Work document | `brave-sow` — has its own house tone (South African English, "Brave will…" framing, no em dashes in headings — much of this overlaps with FJ's personal conventions, but the document represents the company, not him individually) |
| Brand positioning, customer language, tone-of-voice strategy | `product-marketing` |
| An email, Slack message, ticket, commit, or personal document FJ is sending as himself | `fj-voice` |

If a request is genuinely ambiguous between "FJ writing personally" and "Brave writing
as a company" (a borderline case: a status update in a client Slack channel, a
LinkedIn post about work), ask rather than guess — the two read very differently and
picking wrong is embarrassing in exactly the way this skill exists to prevent.

## The four registers

| ID | Register | Test | Source in the corpus |
|---|---|---|---|
| R1 | External / client-facing | Someone outside Brave will read it and it represents Brave | `client_email` |
| R2 | Internal chat | Colleague, low stakes, ephemeral, no permanence expectation | `internal_chat` |
| R3 | Spec / ticket / technical | Asana notes, PR bodies, commit messages, how-tos, code comments | `ticket_spec` |
| R4 | Long-form authored document | 500+ words under FJ's name — wiki pages, proposals-in-prose, essays | **unmeasured** — see profile's `## Known gaps` |

A fifth thing was measured but is **not a register you draft into**: FJ's own typed
instructions to an AI coding tool. It's in the profile purely to calibrate the
invariant core against his least self-conscious writing — nobody asks this skill to
draft FJ's next prompt to Claude on his behalf.

## Selection order

Resolve in this order, stopping at the first signal that applies:

1. **Explicit instruction this turn** — "keep it casual", "this needs to sound
   professional", "this is going to the client".
2. **Named destination** — a client's email address or domain implies R1; a Jira/Asana
   link, a PR, a commit implies R3; "the wiki", "our docs" implies R4 (with the
   unmeasured-register caveat above); a colleague's name with no other context implies
   R2.
3. **Pasted source artifact** — replying inside a Slack thread implies R2 even if the
   content is more formal than usual; replying inside an email thread implies R1.
4. **Length target** — anything under roughly 60 words is never R4, and rarely R1
   unless it's a short client note.
5. **Ask.** Present the four registers (naming R4 as unmeasured, if relevant) as
   options and let the user pick. This is the correct fallback, not a last resort to
   avoid — guessing wrong and drafting the wrong register is a worse outcome than one
   clarifying question.

**Never blend.** A Slack one-liner's casualness averaged with a client email's
formality produces text that reads as neither register — stilted for chat, presumptuous
for email. If genuinely torn between two registers, that's a signal to ask, not to
split the difference.

## Embedded-mode fallback

When `fj-voice` is invoked by another skill or agent mid-task, with no user turn
available to ask a clarifying question, default to **R3 (spec/technical)** and say so
in one line: "Register assumed: spec/technical." R3 is the safest wrong guess in this
set — its baseline is closest to neutral, and an over-formal Slack message costs less
than an accidentally chatty client email.

## R4 in practice

Because R4 has no corpus behind it yet, drafting into it means falling back to the
invariant core plus whichever of R1/R3's deltas is the closer audience match, and
saying so explicitly rather than presenting an invented register as if it were
measured. This is also the one register where humanizer's `PERSONALITY AND SOUL`
guidance would apply, if and when it gets measured — opinion, uncertainty, and uneven
rhythm are appropriate there in a way they are not in R3.
