# Profile section skeleton

The exact structure `~/.agents/fj-voice-profile.md` should follow. Every section
exists for a specific downstream reason — see the annotations below each heading.

```markdown
---
version: <int, bump on every rebuild or meaningful refresh>
generated: <YYYY-MM-DD>
generated-by: fj-voice-profile v<skill version>
humanizer-version-checked: "<the installed humanizer's metadata.version>"
next-refresh-due: <generated + ~6 months>
corpus_words: <int>
corpus_items: <int>
---

## How to use this file
## Provenance and confidence
## Invariant core
   ### Conventions
   ### Measured baseline
   ### Lexicon
   ### Structural habits
   ### Never
## Authentic tells
## Registers
   ### R1 — External / client-facing
   ### R2 — Internal chat
   ### R3 — Spec / ticket / technical
   ### R4 — Long-form authored document
## Calibration sample
## Known gaps
## Changelog
```

## Why each section is shaped the way it is

**`## How to use this file`** — one paragraph, always the same message: this file
outranks generic style rules including humanizer's, its contents are never quoted
verbatim into a deliverable, and it describes FJ's writing rather than being an
example of it.

**`## Provenance and confidence`** — a table of register → item count → word count →
date range → confidence (`high` / `low` / `unmeasured`). Confidence is `low` under
2,500 words for a register (below that, per-1000-word rates carry too much sampling
noise to trust) and `unmeasured` when a register has zero corpus support. State the
automated contamination-screen result here (a percentage, plus what — if anything —
was excluded and why) so a reader can see the corpus's hygiene at a glance rather than
having to trust it blindly.

**`## Invariant core`** — everything true regardless of register, split into four
subsections:
- `### Conventions` — spelling variant (with a real count backing it, not assumed from
  a house-style document), any hard formatting rules inherited from elsewhere (e.g. no
  em dashes in headings, from `brave-sow`).
- `### Measured baseline` — a table comparing the same metrics across every register,
  so the *contrast* between registers is visible rather than buried in four separate
  blocks. Always include burstiness (sentence-length stdev/mean) — it's the single
  best structural discriminator against generic AI output, which tends toward even,
  metronomic rhythm.
- `### Lexicon` — greeting and sign-off inventories per register where they exist,
  cross-register recurring words. Nothing invented; every entry traces to
  `voice_stats.py`'s output.
- `### Structural habits` — qualitative, synthesised from the register-reader
  subagents' answers, but generalised to whatever holds true *across* registers
  (register-specific habits belong in the `## Registers` section instead, as deltas).
- `### Never` — anti-patterns specific to this person, not generic AI tells (those
  belong in `## Authentic tells` instead, mapped against humanizer).

**`## Authentic tells`** — a table: humanizer's pattern (cited as `§N Name`, both
together, since section numbers aren't permanently stable) → FJ's measured stance →
verdict (`mine, preserve at the measured rate` or `not mine, humanizer's default
applies`). Every "mine" verdict needs a real count behind it. Where there's no
measured signal for a pattern, say so and defer rather than inventing a stance — most
patterns will land here, and that's fine; it means the person doesn't write like a
model needing correction on most of humanizer's 33 patterns, which is itself a useful,
honest finding.

**`## Registers`** — one subsection per register, **expressed as deltas from the
invariant core only.** A register block that restates a core value instead of
expressing the difference will drift out of sync with the core on the next refresh.
Cover, per register: when it applies (the audience/artifact test, not the app it's
typed into), the measured deltas that matter, structural habits specific to that
register (opening moves, how bad news lands, pushback style, scope-declining, where
humour does and doesn't appear), and an explicit "never" list for that register alone.
For any register with zero corpus support, say so plainly (`**Unmeasured**`) rather
than filling the section with invented specifics — a register the skill has no
evidence for should make the skill ask or fall back to the core, not guess with false
confidence.

**`## Calibration sample`** — one reconstructed (never verbatim) passage per measured
register, 60-120 words, written as a discrete quotable block. This exists specifically
so `fj-voice` can hand a contiguous chunk of prose to humanizer as its Voice
Calibration sample without paraphrasing the whole profile file first — humanizer's own
precedence rule ("a sample outranks this skill's style rules") does the rest of the
work once it has this in hand.

**`## Known gaps`** — every register or claim that isn't fully backed by evidence:
unmeasured registers, any never-list claim that hasn't cleared the 5,000-word evidence
threshold, any spelling-compliance number that might really be code/API-reference
spelling rather than a genuine preference. Say these plainly rather than letting a
confident-sounding document imply more certainty than the corpus actually supports.

**`## Changelog`** — one line per version: date, what changed, and why (source added,
contamination found and excluded, a register crossed the confidence floor). This is
what lets a future refresh understand what's actually new versus what's always been
true.

## The one rule that matters most

**No number enters the profile that `voice_stats.py` didn't produce.** If a number
would be useful and the script doesn't compute it yet, add it to the script. Writing
down a plausible-sounding estimate by hand is exactly the failure mode this whole
design exists to prevent — a wrong number in a markdown file looks just as
authoritative as a right one, forever, until someone happens to check.
