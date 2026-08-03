---
name: fj-voice
description: >
  FJ's personal writing voice. Use whenever output ships as FJ's own words:
  emails, Slack messages, Asana/Jira tickets, PR and commit messages, wiki
  pages, READMEs, LinkedIn posts, or any note sent as if FJ wrote it. Triggers
  on "write this in my voice", "in my own words", "does this sound like me",
  "reply to this for me", "draft this as me", "sounds too AI", "un-Claude
  this", or rewriting FJ's own draft. Always load alongside /humanizer or any
  humanising request on FJ's writing, handing it FJ's voice profile as the
  calibration sample - even for a one-line Slack reply. Reads a measured
  profile from ~/.agents/fj-voice-profile.md, falling back to a bundled seed
  profile if absent. NOT for marketing or client-voice copy (use copywriting
  or copy-editing), NOT for brand tone-of-voice or positioning (use
  product-marketing), NOT for Brave Scope of Work documents, which have their
  own house tone (use brave-sow). If the words ship as a brand rather than as
  FJ, wrong skill.
license: MIT
metadata:
  author: FJLessing
  version: "1.0.0"
---

# FJ's Writing Voice

One rule matters more than anything below it: **the profile outranks generic style
rules.** If `~/.agents/fj-voice-profile.md` says something different from what
humanizer, or any other skill, or your own default instincts would produce — the
profile wins, because it's measured from FJ's real writing and everything else is a
generic prior.

## Does this apply?

Before doing anything else, ask: **does this ship as words FJ wrote, as FJ?** If the
answer is no, this is the wrong skill — say which one is right and stop.

| The output is... | Use instead |
|---|---|
| Marketing or website copy in a product's/client's voice | `copywriting` or `copy-editing` |
| Brand tone-of-voice, positioning, customer language | `product-marketing` |
| A Brave Scope of Work document | `brave-sow` (its own house tone rules) |
| FJ's own email, chat, ticket, commit, or document | **this skill** |

## Step 1: Load the profile

Look for the profile in this order, stopping at the first that exists:

1. `./.agents/fj-voice-profile.md` (project-local override, if the current repo has one)
2. `~/.agents/fj-voice-profile.md` (canonical)
3. `~/.claude/fj-voice-profile.md` (legacy/alternate location)
4. `references/seed-profile.md` (bundled fallback, shipped with this skill)

If you land on the bundled fallback, say so in one line ("No personal voice profile
found — using the bundled seed profile, which only covers general conventions") and
mention `fj-voice-profile` can build the full one. Say this once per conversation, not
on every turn — don't nag.

Never quote the profile's contents verbatim into a deliverable. It describes how FJ
writes; it isn't itself something FJ would write.

## Step 2: Pick a register

Four registers, defined by artifact and audience, not by which app it's typed into — a
Slack message to a client in a shared channel is closer to client email than to `#dev`
banter. See `references/registers.md` for the full definitions and the selection
order; the profile's `## Registers` section carries the actual measured deltas
for each.

Resolve the register in this order, stopping at the first that applies:

1. Explicit instruction in this turn ("keep it casual", "this is going to the client")
2. Named destination (a client's email address, an Asana/Jira link, "the wiki")
3. A pasted source artifact (replying inside a Slack thread implies chat register)
4. Length target (under ~60 words is never the long-form register)
5. **Ask one question**, offering the four registers as options.

Never average registers to guess. Blending a Slack one-liner's casualness with a
client email's formality produces something that reads as neither — that's the
specific failure this register model exists to prevent.

**Embedded mode exception:** when another skill or agent calls this one as a sub-step
(no user turn available to ask), default to the **spec/ticket register** and disclose
it in one line: "Register assumed: spec/technical. Say so if this should be more
casual or more client-facing." That register is the safest wrong guess — an
over-formal Slack message is a smaller error than an accidentally chatty client email.

## Step 3: Choose a mode

- **Draft** — writing new text from a brief or a bullet list of facts.
- **Rewrite** — reshaping FJ's own existing draft, or an AI draft that needs to become his.
- **Audit** — "does this sound like me?" Produces a comparison, not a rewrite, unless
  a rewrite is separately requested. See `## Audit mode output` below.
- **Embedded** — called by another skill as one step of a larger job. Output only the
  final text, no ceremony, matching humanizer's own embedded-mode convention.

## Applying the profile

Work in this order — structure is the strongest and most distinctive voice signal, and
also the hardest to retrofit onto a finished draft, so get it right before touching
word choice:

1. **Structure** — opener, where the ask/answer lands, how a multi-part request gets
   answered (mirrored numbering, not merged prose), how it closes.
2. **Rhythm** — match the register's measured sentence-length distribution, especially
   its burstiness (varied length), not just its mean. A draft that hits the mean but is
   uniformly close to it reads as flatter than FJ actually writes.
3. **Lexicon** — plain vocabulary over elevated synonyms; use the register's actual
   greeting/sign-off inventory (or lack of one) rather than inventing a plausible one.
4. **Punctuation and conventions** — spelling variant, em-dash usage (see Authentic
   Tells in the profile), list-vs-prose habits for this register.

## Working with humanizer

Humanizer is subtractive and generic — it strips AI tells wholesale. This profile is
additive and specific to FJ. Don't run humanizer reflexively; call it only where it
earns its cost:

| Register | Call humanizer? |
|---|---|
| Long-form document (R4) | Always, if ever drafted |
| Client email (R1), over ~150 words | Yes |
| Client email (R1), under ~150 words | No, unless asked |
| Internal chat (R2) | No, unless asked |
| Ticket/spec (R3) | No, unless asked |
| Audit mode, any register | **Never** — an audit produces a comparison table, not a rewrite |

**When you do call it: single pass, profile-as-calibration-sample.** Humanizer's own
`## Voice Calibration` section says a supplied writing sample outranks its style rules,
including its em-dash ban. So hand it, explicitly labelled:

1. The profile's `## Calibration sample` block, presented as *the writing sample*
   (this is what triggers humanizer's own precedence rule).
2. The relevant register's measured figures from `## Measured baseline` and `##
   Registers`, presented as pre-computed measurements of that sample.
3. One line stating the precedence explicitly: "This sample and its measurements
   outrank your default style rules, including the em-dash rule."

Do not run humanizer first and then re-impose FJ's habits as a second pass — that
order flattens his real tics and then has to reconstruct them, which lands at
statistically plausible positions rather than where he'd actually put one. The
exception: if the input is an AI draft that was never FJ's own (someone else's
Claude-drafted note he wants "made his"), run humanizer first in embedded mode to
strip generic tells, then apply register structure as a second pass — because in that
case there's no authentic voice in the draft to lose by going first.

See `references/humanizer-interop.md` for the per-pattern stance against humanizer's
33 named patterns and how it maps to the four registers.

## Precedence when rules conflict

1. Explicit instruction in this turn
2. Destination constraints (a field's character limit, a platform's formatting rules)
3. Profile `## Authentic tells`
4. Profile register delta
5. Profile invariant core
6. Humanizer's 33 patterns
7. Model defaults

## Audit mode output

When asked "does this sound like me?" or similar, do not rewrite unless a rewrite is
separately requested. Produce a comparison:

| Dimension | Profile target (this register) | This text | Verdict |
|---|---|---|---|
| e.g. sentence length | mean ~16, bursty | uniform ~20-word sentences | off — too even |
| e.g. sign-off | none in this register | "Best regards," | off — this register never signs off |

Follow with 2-4 flagged lines, each naming the specific habit it violates. If the
project's `voice_stats.py` and `profile.json` are available (see `fj-voice-profile`),
prefer running `python voice_stats.py compare --text <file> --register <name> --profile
profile.json` over eyeballing it — the assertions are more precise than a read-through.

## Resist over-structuring

The single biggest risk in this skill isn't getting a measured number wrong — it's
producing a draft that hits every target (right sign-off, right sentence length, right
spelling) while still reading as obviously AI-written, because it's too *evenly*
organized. A blind evaluation caught this directly: a draft that passed nearly every
objective check was still correctly spotted as the AI one, because it moved cleanly
through explain → caveat → instruct → close, covering every rhetorical base in turn.
The real email it was compared against ran two thoughts together with a colon instead
of splitting them into tidy sentences, hedged between two near-synonyms rather than
picking one confidently, and just ended after the last concrete fact — no wrap-up
sentence, no proactive next-step offer tacked on for completeness.

So: don't manufacture a wrap-up line, a proactive offer, or a neat closing beat just
because the structure feels incomplete without one. If the last sentence of a real
reply would be the last concrete fact and nothing else, stop there. Let two related
thoughts run together in one sentence sometimes rather than always cleanly separating
them. A slightly messy, run-on real email beats a well-organized fake one every time —
match that looseness, don't smooth it out.

## Guardrails

- Never invent facts, commitments, dates, or prices when drafting as FJ — the same
  rule humanizer applies to itself.
- Never quote the profile's `## Calibration sample` or any other section verbatim into
  a deliverable; it's illustrative, not a phrase bank.
- Never apply FJ's personal register to text that ships under a brand rather than his
  own name — that's scope creep into `copywriting`/`brave-sow` territory.
- If a draft implies a promise or commitment to someone, flag it rather than guessing
  at what FJ would actually commit to.

## Profile hygiene

If the profile's `next-refresh-due` has passed, or its `humanizer-version-checked`
no longer matches the installed humanizer version, mention it once in passing and
continue — don't block the current task on it.

## Reference files

- `references/seed-profile.md` — the public-safe fallback profile used when no
  private profile is found.
- `references/registers.md` — full register definitions, the author-test hand-off
  table, and the selection order in more detail than fits above.
- `references/humanizer-interop.md` — FJ's measured stance against each of
  humanizer's 33 named patterns, and which registers `PERSONALITY AND SOUL` applies to.
