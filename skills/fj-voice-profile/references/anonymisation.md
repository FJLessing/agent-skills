# The anonymisation gate

This runs before the finished profile is written to disk — not as cleanup afterward.
Treat it as a hard gate with a pass/fail check, not a "be careful" reminder.

## The core principle: reconstruct, don't quote

The default for any illustrative text in the profile is a **syntactic
reconstruction**: keep the sentence shape, the opener, the punctuation, the rhythm, the
hedge pattern — and swap the subject matter for something invented. The syntax is the
data the profile needs; the topic is never information the profile needs, and carrying
it forward is pure risk with no offsetting benefit.

**Worked example** (entirely fictional, to illustrate the shape of the transformation
— never use a real client name even in an example inside this repo, which is public):

> "Hey — quick one, the Meridian staging deploy is blocked on the cert, can we push
> the demo to Thursday?"

Reconstructed, for the profile:

> "Hey — quick one, the staging deploy is blocked on a cert, can we push the demo to
> Thursday?"

The client name is gone; the sentence shape, the "quick one" opener, the em-dash-then-
aside structure, and the specific ask-phrasing all survive. That's the trade this gate
makes everywhere.

## When verbatim is allowed

Only for fragments under ~12 words that contain **none** of: a proper noun, a figure, a
date, a commercial term, a URL, or anything that reads as a direct quote a colleague or
client would recognise. In practice this means sign-offs, greetings, and short
connective tics ("Right, so…", "Happy to be wrong here, but…") are exactly the
fragments this exception is for — and, not coincidentally, they're also the
highest-value fragments in the whole profile, since a real greeting inventory is worth
more than an invented one.

## Hard blocklist

Person names (including colleagues), client and project names, domains, exact amounts,
dates, contract terms, ticket IDs, URLs, phone numbers, and anything high-entropy
(tokens, keys, secrets). Substitute with role placeholders when a name needs to appear
in illustrative text at all: `[client]`, `[colleague]`, `[project]`, `[vendor]`.

The bundled `scrub.py` handles most of this automatically at the corpus level (see its
`scrub_entities`, `SA_PHONE`, `EMAIL`, `MONEY`, `SECRET` patterns) — this gate is the
second, manual check on the *finished profile document*, not a replacement for
automated scrubbing upstream.

## Building and extending the entity map

Start from `entity-map-template.json`. Populate it from sources that enumerate real
identities cheaply: Slack's user-search tool, Asana's `get_users`, and the distinct
recipient domains and Asana project names a corpus gathering pass surfaces.

**Case-insensitive matching, always** — an earlier version of `scrub.py` matched short
aliases case-sensitively to reduce false-positive risk, and it leaked a client name
and the account owner's own first name straight into the corpus in lowercase form
(a lowercase mid-sentence mention of a short client alias, and a mention of "him" by
first name in a casual aside). Word boundaries are what prevent over-matching; letter
case never did. Under-redaction is a privacy breach; over-redaction is, at worst, a
cosmetic annoyance — the trade is deliberately one-sided.

**A recipient's own name is not enumerable the way a colleague's is.** The entity map
can list every colleague and client FJ works with, but it can't pre-populate every
external contact's first name he's ever emailed. Don't rely on the entity map to catch
these — instead, strip greetings down to the salutation word alone (`Hi`, `Hey`,
`Morning`) and drop the name portion unconditionally, regardless of whether it happens
to be in the map. `scrub.py`'s `harvest_greeting` already does this.

## Verification, not vibes

After writing the profile (or before, on a draft), run an actual check:

```bash
python - <<'PY'
import json, pathlib, re
em = json.loads(pathlib.Path("<scratchpad>/raw/entity_map.json").read_text(encoding="utf-8"))
profile = pathlib.Path(r"~/.agents/fj-voice-profile.md").expanduser().read_text(encoding="utf-8")
aliases = []
for g in ("colleagues", "clients", "employer"):
    for ph, al in (em.get(g) or {}).items():
        aliases += [(a, ph) for a in al]
aliases += [(a, em["self"]["placeholder"]) for a in em["self"]["aliases"]]
leaks = [a for a, ph in aliases if re.search(rf"\b{re.escape(a)}\b", profile, re.I)]
print("LEAK CHECK:", leaks or "PASS")
PY
```

**Zero hits required.** A hit on FJ's own name or his own employer's name, in a
document that is inherently *about* FJ and lives privately outside the public repo, is
not a leak — the profile is allowed to say "FJ" and "Brave" about its own subject. A
hit on anything else is real and must be fixed before the file is committed to disk in
its final form.

**Then do the read-aloud pass anyway.** The grep only catches known aliases. Read the
finished file once, all the way through, as if you were a stranger who'd stumbled on
it, and ask what would embarrass FJ or a client if seen out of context — a situation
described specifically enough to be identifiable even without a name attached, an
amount, a distinctive phrase that functions as a direct quote in disguise. Fix anything
that fails this test before moving on; this step is where judgment does work that no
regex can.

## A gap the entity map can't close on its own

The entity map catches colleagues and clients FJ works with regularly, but it can't
enumerate every third party who happens to be *mentioned* in his correspondence — a
client's own admin contact named mid-sentence ("an admin on your side like X would
need to resolve this"), for instance. This was caught during evaluation, not during
scrubbing: the name never reached the finished profile because the qualitative
register-readers' strict no-proper-noun quote cap (see Step 5 of the main SKILL.md)
acted as a second line of defence, but it sat unredacted in the intermediate scrubbed
corpus. That corpus lives only in the session scratchpad and is never committed or
shipped, so this specific instance caused no exposure — but it's a real gap in
`scrub.py`'s entity-map approach, worth closing on a future refresh: a generic
capitalised-name-in-context detector (a title-case word following "like", "such as",
"named", or preceding "would need to" / "can help with") to catch mid-body third-party
mentions the entity map was never told about, flagged for manual review rather than
auto-redacted (false positives on this kind of heuristic are common enough that
auto-redaction would over-scrub ordinary sentences).

## Provenance: record shape, never content

The profile's provenance section should read like `sources: sent email (n=49,
2025-01 to 2026-07), internal chat (n=212), tickets (n=26)` — counts, date ranges, and
confidence tags. It should never include subjects, thread identifiers, channel names,
or counterparty names. If a provenance note ever needs a specific example to make a
point (as the first build's did, to explain why two files were excluded as
AI-authored), name the artifact by its file path within the repo — never a person or a
client.
