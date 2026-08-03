# Stance against humanizer's 33 patterns (v2.9.1)

Humanizer (`~/.agents/skills/humanizer`) is subtractive and generic — its 33 named
patterns are calibrated against AI writing in general, largely from encyclopedic and
long-form prose. This file records, per pattern, whether FJ's measured writing needs
any override before a calibrated rewrite runs. Where the profile has a real measurement
against a pattern, it's noted below; where it doesn't, the entry says so and defers to
humanizer's default rather than inventing a stance with no evidence behind it.

Cite humanizer's patterns by **section number and name together** (`§14 Em Dashes`),
because its own `AGENTS.md` commits to keeping numbering stable but not permanently —
a version bump could renumber. The profile records
`humanizer-version-checked` for exactly this reason: if it no longer matches the
installed version, treat section numbers here as approximate and re-verify before
citing one as authoritative.

## Measured overrides

| § | Pattern | FJ's measured stance |
|---|---|---|
| 14 | Em Dashes (and En Dashes) | **No override — confirms humanizer's default.** 0.0/1000w in every register he'd draft into (client email, chat, tickets); only 1.73/1000w in his own typed prompts to a tool, which isn't a drafting register anyway. Strip them; there's no tell to preserve. |
| 10 | Rule of Three Overuse | Rare across every register (0.0–0.76/1000w, one small-sample outlier at 2.12). Not a tell worth preserving. Humanizer's default (avoid forcing triads) applies as-is. |
| 7 | Overused "AI Vocabulary" Words | FJ genuinely uses a few words that also sit on generic AI-vocabulary watch-lists — "additionally", "reach out", "ensure" — but at low counts, all below the profile's 5,000-word evidence threshold for a binding claim. Don't hard-exempt these from humanizer's cleanup; do note that losing an isolated instance during a rewrite is a small, acceptable loss rather than a voice violation worth fighting for. |
| 13 | Passive Voice and Subjectless Fragments | Measured at a moderate, unremarkable rate (6–12 per 100 sentences, regex-approximated) across every register. No override — defer to humanizer's default. |
| 23–24 | Filler Phrases / Excessive Hedging | Hedge rate varies sharply by register (5.3–28.0/1000w — see the profile's Measured Baseline), but the *shape* of FJ's hedging (one hedge word immediately paired with a committed action) is already close to what humanizer's cleanup produces. No conflict; apply humanizer's default. |
| 26 | Hyphenated Word Pair Overuse | Zero occurrences of humanizer's watch-list compounds found in the corpus. No conflict. |

## No measurement, defer to default

Every other numbered pattern (§1–6 content patterns, §8 copula avoidance, §9 negative
parallelisms, §11 elegant variation, §12 false ranges, §15–19 style patterns other than
em dashes, §20–22 communication patterns, §25 generic positive conclusions, §27–33)
has no corpus evidence either confirming or contradicting humanizer's default
treatment. Run humanizer's standard pass on these; there's nothing in FJ's measured
writing that argues for an exception.

## Register-to-`PERSONALITY AND SOUL` mapping

Humanizer's own guidance restricts its `PERSONALITY AND SOUL` section to "blog posts,
essays, opinion, personal writing" — for encyclopedic, technical, or reference text,
neutral plain prose *is* the correct human voice, not a gap to fill.

Applied to FJ's four registers:

- **R3 (spec/ticket/technical)** — `PERSONALITY AND SOUL` does **not** apply. The
  qualitative read of this register found humour "essentially absent" and flatness
  correct for it — this is one of the places FJ's own measured voice agrees with
  humanizer's own carve-out, not a case that needs special handling.
- **R1 (client email)** — applies partially, only where the qualitative read found
  humour genuinely present (casual/ongoing threads, status updates) — never in
  security incidents, privacy questions, or first contact with someone new.
- **R2 (internal chat)** — applies, with the same register-specific exception the
  profile notes: never in the bad-news/mistake-admission move, never client-facing.
- **R4 (long-form document)** — would apply fully, if and when this register gets
  measured. It's the one register in this profile where `PERSONALITY AND SOUL` maps
  cleanly onto humanizer's own stated scope.

## The general rule for composing the two

Humanizer strips; the profile adds. Feed humanizer the profile's `## Calibration
sample` as its writing sample (see the main SKILL.md's "Working with humanizer"
section) rather than trying to manually reconcile pattern-by-pattern every time —
humanizer's own precedence rule ("a sample outranks this skill's style rules") does
that reconciliation automatically once it has the sample in hand. This file exists so
that when a specific pattern conflict comes up, there's a documented, measured answer
rather than an improvised one.
