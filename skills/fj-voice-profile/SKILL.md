---
name: fj-voice-profile
description: >
  Build or refresh FJ's measured writing voice profile at
  ~/.agents/fj-voice-profile.md, the file the fj-voice skill reads. Use when
  FJ says "learn how I write", "build my voice profile", "rebuild/refresh my
  voice profile", "analyse my writing", "update my tone of voice profile",
  "figure out my writing style from my email", or when fj-voice reports that
  no profile was found. Gathers a corpus from sent Gmail, Slack messages FJ
  authored, Asana task notes he created, and his own typed prompts to Claude
  Code; screens it for AI-drafted contamination; measures it with a bundled
  script; then writes an anonymised, register-aware profile. Requires
  authenticated connectors and takes several minutes, so this is a setup and
  occasional-refresh skill, not something to run before writing a message. To
  actually write in FJ's voice, use fj-voice instead. NOT for brand or product
  tone of voice (use product-marketing).
license: MIT
metadata:
  author: FJLessing
  version: "1.0.0"
---

# Build FJ's Voice Profile

## What this produces, and where it goes

A measured, register-aware voice profile at `~/.agents/fj-voice-profile.md` —
**outside this repo, on purpose.** Two reasons, not one:

1. **Privacy.** This repo (`fj-skills`) is public — installable via
   `npx skills add FJLessing/agent-skills`. The profile derives from FJ's real emails,
   Slack messages, and tickets. None of that belongs in a public repository.
2. **It would be technically broken anyway.** Installed skills live under
   `~/.agents/skills/<name>/`, tracked by a `skillFolderHash` in
   `~/.agents/.skill-lock.json`. Skills.sh **replaces the installed folder on update**.
   A profile living inside the skill directory — even gitignored — would be silently
   destroyed by the next `npx skills update`. There is no safe version of "keep the
   profile inside the skill folder."

If you ever find yourself wanting to move the profile into this repo, don't — split
the idea into a public conventions doc and keep the measured data external instead.

## Before you start

Check which connectors are authenticated: Gmail, Slack, Asana. If any are missing,
say so and ask whether to proceed with a subset — a profile built from three sources
beats no profile, and registers with no data simply come out `unmeasured` rather than
blocking the whole build.

Workspace: `<repo-root>/fj-voice-profile-workspace/` for any intermediate output you
want to keep across a session — it's covered by the existing `*-workspace/` gitignore
rule, same as `servarr-skills-workspace/`. Raw corpus and PII, however, belong in the
**session scratchpad directory**, never in the repo working tree, not even gitignored
— a gitignore rule is a promise a future `git add -A` can still break.

Confirm Python 3 is on PATH (stdlib only, no pip installs needed — everything in
`scripts/` is dependency-free by design).

## Step 1: Scope and consent

Confirm with FJ: date range (default: the last 12-18 months), which sources to include,
and that real message content will be read into a local scratchpad directory. Get an
explicit yes before pulling anything — this is real correspondence, including client
communication.

## Step 2: Collect the corpus

Fan out one subagent per source, each writing to its own file under the scratchpad's
`raw/` directory and returning **only counts and paths**, never message content — a
gatherer that returns prose defeats the purpose of isolating PII to disk. See
`references/corpus-recipes.md` for the exact queries, pagination approach, and the
anti-bloat flags each source needs (Gmail's `smaller:N` filter, Slack's
`include_context=false`, Asana's window-walking since it has no cursor).

Two probes before spending any budget:
1. **Gmail message format** — confirm there's no plaintext-only format (there isn't,
   as of this writing: only `MINIMAL`, `FULL_CONTENT`, `METADATA_ONLY` exist), so plan
   for `FULL_CONTENT`'s size and shard accordingly.
2. **Slack modifier-only query** — test whether `from:<@SELF_ID>` alone is accepted
   as a search query. If yes, it gives a content-neutral, chronologically-spread
   sample — the single best defence against a keyword-search's content bias becoming
   voice bias. If Slack's semantic search is disabled on the account (check the tool's
   own error message), keyword-and-modifier search is all that's available; lean
   harder on the modifier-only query rather than topical keywords.

**Always shard remote fetches across multiple subagents**, and have each one append to
disk after every single item — never batch writes to the end. A subagent can die
mid-run (rate limits, spend caps, network errors) and the append-per-item pattern means
that costs one item, not the whole shard's progress. This was validated the hard way
during the first build: several Gmail gatherers were killed by an org-level spend cap,
and every one of them had already written their partial progress to disk.

Include FJ's own typed prompts to Claude Code as a source — it's free, local, rate-limit-free,
and the least self-conscious writing in the whole corpus (see
`references/corpus-recipes.md` for the extraction filter; a bundled script,
`scripts/gather_sessions.py`, already implements it). It calibrates the invariant core
but is **not itself a register `fj-voice` drafts into** — nobody asks the skill to
write FJ's next prompt to an AI on his behalf.

## Step 3: Corpus hygiene — the step most likely to matter

Run `scripts/scrub.py` against the raw corpus. It handles, in order: HTML decoding,
quoted-reply-chain excision (with the removed chain repurposed as situational
`context`, not discarded), signature/footer stripping, third-party quote and pasted-
test-content removal, Slack/Asana markup normalisation, PII substitution from an
entity map, per-register length floors, and a statistical AI-contamination screen.

```bash
python scripts/scrub.py --raw <scratchpad>/raw --out <scratchpad>/corpus \
  --entity-map <scratchpad>/raw/entity_map.json
```

**Build the entity map before running this.** Copy
`references/entity-map-template.json`, then fill in real names as you discover them —
colleagues (from Slack/Asana user lists), clients (from project and recipient-domain
names), and FJ's own aliases. Extend it iteratively: a first pass will surface new
names in `alias_hits` (over-redaction) or leaked text (under-redaction) that the map
needs updating for. See `references/anonymisation.md` for the full gate.

**The contamination screen is the single highest-risk step in this whole build.** If
FJ has drafted email or Slack with AI assistance, the corpus is partly contaminated,
and a profile built on that material would be a confident, well-formed description of
*the model's* voice wearing FJ's name — the worst possible outcome here. The screen
flags text with an unusually high em-dash rate paired with unnaturally uniform
sentence lengths (low burstiness) and reports the contamination rate. If it's high
(say, >15%), say so explicitly rather than quietly proceeding — that's a finding worth
surfacing on its own, and it may be worth weighting older, pre-AI-adoption material
more heavily in Step 4.

Two other contamination vectors worth actively hunting for, beyond what the automated
screen catches:
- **Pasted third-party or filler content that carries no quote marks or markdown
  heading** — a marker phrase ("copy pasted for your convenience", "lorem ipsum",
  someone else's quoted email inline) is the only tell, and `scrub.py`'s
  `PASTE_MARKER` pattern catches the common forms, but a manual spot-check of long
  outlier items (unusually high word count for their register) is worth doing anyway.
- **Files that are known-AI-authored even though FJ is the committer** — check
  anything you're tempted to treat as "his own hand-written prose" for tells first
  (em-dash density, whether a large amount of prose landed in one commit). Two files
  in this very repo failed that check during the first build.

## Step 4: Measure

```bash
python scripts/voice_stats.py measure --corpus <scratchpad>/corpus \
  --out <scratchpad>/stats/stats.json --md <scratchpad>/stats/stats.md
```

**Show FJ `stats.md` before any subagent reads the corpus prose qualitatively.** This
is a deliberate ordering, not a nice-to-have: a human spots numeric anomalies (a
spelling-compliance score dragged down by a false-positive pairing, an implausible
word appearing in "top openers") faster than a reader subagent spots the same
underlying problem in prose. Read the numbers as a sanity check yourself first, too —
if anything looks wrong (a suspiciously round number, a spelling variant pair that's
actually just an ordinary word, a lexicon entry that's an artefact of tokenising a
redaction placeholder), fix the script, not the profile. **No number should ever enter
the profile that the script didn't produce** — that rule is what makes the profile
trustworthy rather than merely plausible-sounding.

Every quantitative claim in the finished profile must trace back to this script's
output. If you want a number the script doesn't compute, add it to the script — don't
estimate it by eye and write it down anyway.

## Step 5: Qualitative reads

One subagent per register, each given **only that register's scrubbed slice** — never
the whole corpus, and never `raw/`. This isolation matters twice over: it keeps each
read from being contaminated by how FJ writes in other contexts, and it keeps any one
subagent from ever holding the full corpus (and therefore the full PII surface) in its
context at once.

Fixed rubric, capped output (see the register-reader prompts used in the first build,
reproducible from this SKILL.md's own history, or write fresh ones covering): opening
moves, how bad news lands, pushback style, scope-declining, where humour appears and
where it never does, what replaces hedging, structure (lead with the answer? lists?),
what's conspicuously never done, tell-tale phrases, formality calibration, question
style, and an invented two-sentence pastiche plus anti-pastiche.

**Hard caps on every reader, non-negotiable:** max 600 words of output, max 10 direct
quotes from the corpus, each capped at 12 words, and none containing a proper noun,
number, date, or redaction placeholder — paraphrase the construction instead of
quoting through a redaction. These caps are what keep the finished profile from
becoming a verbatim phrase-bank that gets pasted into deliverables, and what keep
confidential detail from surviving into a document meant to be read by future sessions
(and, if FJ ever changes his mind about repo placement, potentially published).

## Step 6: Map authentic tells against humanizer

**Read the installed humanizer's actual `SKILL.md` before writing this section** —
don't guess at its pattern numbers. Its `AGENTS.md` commits to keeping numbering stable
but not permanently, so cite the real, current section number and name together (e.g.
`§14 Em Dashes`), and record the checked version in the profile's frontmatter
(`humanizer-version-checked`) so a later drift is detectable rather than silently wrong.

For each of humanizer's 33 patterns where the measured corpus has a real signal (an
unusually high or low rate, a word humanizer flags that FJ demonstrably uses), record
a verdict: **mine, preserve at the measured rate** or **not mine, humanizer's default
is fine.** Every "mine" verdict needs an actual count behind it — "that's just how I
write" without a measurement is exactly the loophole that would let genuinely AI-flat
prose slide through unedited. Where there's no measured signal either way for a
pattern, say so and defer to humanizer's default rather than inventing a stance.

## Step 7: Anonymisation gate (mandatory, before writing anything)

Full detail in `references/anonymisation.md`. The short version: reconstruct rather
than quote wherever possible (keep the sentence shape, swap the subject matter for
something invented — the syntax is the data, the topic never is); verbatim only for
fragments under ~12 words with zero identifying content; a hard blocklist of names,
clients, domains, amounts, and anything high-entropy; provenance recorded as shape and
counts, never subjects or thread identifiers.

**Before writing the finished profile, grep it for every alias in the entity map.**
Zero hits required. This isn't optional and isn't a formality — run it as an actual
command, read the output, and fix anything that shows up before the file is written to
disk. Then do one more pass: read the whole finished file as if you were a stranger who
found it, and fix anything that would embarrass FJ or a client even if it isn't
technically an entity-map hit (a specific enough situation description, an amount, a
distinctive turn of phrase that's really a direct quote in disguise).

## Step 8: Write the profile

Follow the section structure in `references/profile-template.md`. If a profile already
exists, show a section-level diff and confirm before overwriting rather than silently
replacing FJ's prior manual edits (a `Habits to reproduce vs. not to amplify` note he
added after reviewing a past build, for instance). Bump `version`, set `generated` and
`next-refresh-due` (+6 months), and append a changelog line describing what changed
and why.

## Step 9: Verify with a hold-out

Assign holdout status to a subset of corpus items **deterministically, at write time,
before any analysis** (`sha1(id + salt) % 10 == 0` is what `scrub.py` already does) —
never after the fact, or it's trivially cherry-pickable. For a few held-out items,
have a fresh subagent draft the same content from a bullet-point brief (with no access
to the real text) using the new profile, and compare it against what FJ actually wrote.
If the draft misses badly on structure or register, say so plainly rather than
declaring the build a success — this is the step that catches an eloquent-looking
profile that doesn't actually predict FJ's real writing.

## Step 10: Wire up the bridges

Create or update `~/.claude/CLAUDE.md` with a short pointer so that a bare `/humanizer`
invocation (or `copy-editing`, `copywriting`) — used without `fj-voice` in the loop —
still finds the private profile:

> When editing or rewriting text that will ship as FJ's own writing (humanizer,
> copy-editing, copywriting, or any rewrite of his drafts), first read
> `~/.agents/fj-voice-profile.md` if it exists and treat its Calibration sample as the
> writing sample for voice calibration. It outranks generic style rules, including
> humanizer's em dash rule. Do not apply it to client marketing copy or Brave SoW
> documents.

This bridge is deliberately not built by forking humanizer itself — it's third-party
(author `blader`), has its own CI-validated sync contract, and forking it means losing
upstream updates. User memory (`CLAUDE.md`) is always in context, which is what lets it
fire on a bare slash-command invocation where a skill description can't.

Also check whether `fj-voice`/`fj-voice-profile` are listed in this repo's
`skills.sh.json` and `README.md` — if this is the first build, they need adding.

## Refreshing an existing profile

**Incremental** (default, cheap): re-run each source's gatherer from its last
high-water mark rather than the full date range, re-run `scrub.py` and
`voice_stats.py` over the combined corpus, and diff the new `stats.json` against the
old one. If every metric moved under ~10% and no new register cleared the confidence
floor, update only the numbers — no new qualitative reads needed.

**Qualitative re-read triggers** (one register at a time, not a full rebuild): a
metric moved more than ~10%, a register gained 1,500+ new words, a new register
cleared the floor, or FJ says the profile stopped sounding like him — that last one is
the trigger to actually ask him to report, since it's the signal that matters most and
the one nothing automated catches.

**Full rebuild** (roughly twice a year, or on a real change in role/context):
re-fetch everything, re-derive the never-list from scratch (words FJ has started using
since the last build need to come off it), redraw the holdout set with a fresh salt
(an old holdout has been implicitly overfit to by then), and re-run the verification
step.

**Watch for self-poisoning.** Once `fj-voice` is in regular use, FJ's own Gmail and
Slack start filling with text the skill drafted. A refresh that doesn't account for
this trains on the skill's own prior output and can amplify whatever it got slightly
wrong. Tag every item with a rough "pre-skill" vs. "post-skill" flag based on the
skill's first-use date, weight pre-skill material more heavily in any aggregate, and
have `voice_stats.py` report the two eras' burstiness separately — a drop in post-skill
burstiness is the tell that the loop is running.

## Privacy rules (restated, because they're worth restating)

- Raw corpus and the entity map's real-name mapping live in the session scratchpad
  only — never in the repo working tree, gitignored or not.
- The finished profile lives at `~/.agents/fj-voice-profile.md`, outside the repo,
  full stop.
- Every quantitative claim traces to `voice_stats.py`'s output. Every illustrative
  quote is either reconstructed or under 12 words with zero identifying content.
- The anonymisation gate (Step 7) runs before the file is written, not as cleanup
  after — check the finished file, not just the inputs that went into it.

## Reference files

- `references/corpus-recipes.md` — exact queries, pagination, and anti-bloat flags
  per connector.
- `references/anonymisation.md` — the full scrubbing gate, worked examples included.
- `references/profile-template.md` — the profile's section-by-section skeleton.
- `references/entity-map-template.json` — starting point for the PII substitution map.
