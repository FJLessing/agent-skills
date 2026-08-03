#!/usr/bin/env python3
"""Turn raw/ gatherer output into a clean, PII-free corpus/ ready for measurement.

Nothing downstream ever reads raw/. That separation exists because a scrubber bug is
likely and re-fetching 60 Gmail bodies is expensive — so raw/ is the durable copy and
corpus/ is disposable and regenerable.

The guiding principle for every rule below: **an item counts as FJ's writing only in its
un-quoted, un-pasted prose.** Sent email is mostly the message it replies to; prompts
contain pasted logs; tickets contain pasted client requirements. Measuring any of that
would produce a confident profile of somebody else's voice. So the cleaner is aggressive
and reports what it removed, rather than being permissive and quietly wrong.

Order matters and is not arbitrary — HTML is decoded before quote-stripping because
Gmail's quote markers live inside <blockquote class="gmail_quote">, and PII is scrubbed
before anything is written because corpus/ is what models read.

Usage:
    python scrub.py --raw raw/ --out corpus/ --entity-map raw/entity_map.json
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import statistics
import sys
from collections import Counter
from html.parser import HTMLParser

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from textutil import sentence_lengths, word_count  # noqa: E402

# ---------------------------------------------------------------------------
# 1. HTML
# ---------------------------------------------------------------------------

BLOCK_TAGS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}
DROP_TAGS = {"style", "script", "head", "title", "meta"}


class _Html2Text(HTMLParser):
    """Minimal HTML-to-text that tracks blockquote depth.

    Regex tag-stripping is not an option: real email HTML has nested tables and
    conditional comments that a regex mangles into word-salad, which then silently
    poisons every sentence statistic. Blockquote depth is tracked separately so Gmail's
    quoted chain can be discarded rather than flattened into the body.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._drop = 0
        self._quote = 0
        self.had_blockquote = False

    def handle_starttag(self, tag, attrs):
        if tag in DROP_TAGS:
            self._drop += 1
        elif tag == "blockquote":
            self._quote += 1
            self.had_blockquote = True
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in DROP_TAGS:
            self._drop = max(0, self._drop - 1)
        elif tag == "blockquote":
            self._quote = max(0, self._quote - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._drop or self._quote:
            return
        self.parts.append(data)

    def text(self) -> str:
        return html.unescape("".join(self.parts))


def html_to_text(raw: str) -> tuple[str, bool]:
    if "<" not in raw:
        return raw, False
    parser = _Html2Text()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:
        return re.sub(r"<[^>]+>", " ", raw), False
    return parser.text(), parser.had_blockquote


# ---------------------------------------------------------------------------
# 2. Quoted chains, signatures, greetings
# ---------------------------------------------------------------------------

QUOTE_MARKERS = [
    re.compile(r"(?m)^\s*On .{0,160}?(?:wrote|schreef|het geskryf)\s*:\s*$"),
    re.compile(r"On \w{3,9},? \d{1,2}.{0,90}?<[^>]+>\s*wrote:"),
    re.compile(r"(?m)^\s*-{2,}\s*Forwarded message\s*-{2,}", re.I),
    re.compile(r"(?m)^\s*-{2,}\s*Original Message\s*-{2,}", re.I),
    re.compile(r"(?m)^From:\s*.+\n\s*(?:Sent|Date):\s*", re.I),
    re.compile(r"(?m)^_{10,}\s*$"),
    re.compile(r"(?m)(?:^\s*>.*\n){3,}"),
]

SIG_DELIM = re.compile(r"(?m)^--\s*$")
SIGNOFF_LINE = re.compile(
    r"(?im)^\s*(kind regards|warm regards|best regards|regards|thanks so much|thanks a lot|"
    r"many thanks|thanks|thank you|cheers|best|all the best|speak soon|chat soon|"
    r"talk soon|later|ta)\s*[,.!]?\s*$"
)
GREETING_LINE = re.compile(
    r"(?im)^\s*(hi+|hey+|hello+|morning|good morning|good afternoon|afternoon|howzit|"
    r"dear|hi there|hey there|ja|yo|heya)\b[^\n]{0,45}$"
)
FOOTER_PATTERNS = [
    re.compile(r"(?is)this (?:e-?mail|message|communication).{0,400}?(?:confidential|privileged|intended (?:solely )?for).*$"),
    re.compile(r"(?is)\bPOPIA?\b.{0,400}$"),
    re.compile(r"(?im)^\s*sent from my (?:iphone|ipad|android|samsung|huawei|mobile|phone).*$"),
    re.compile(r"(?is)please consider the environment.{0,200}$"),
    re.compile(r"(?im)^\s*(?:t|tel|cell|mob|mobile|office|o|f|fax|w|web|a|address)\s*[:|]\s*\S.{0,80}$"),
]

# A contact-detail line: "Office:  (+27) 10 900-2213", "Mobile: 083 233 6448",
# "Website: www.example.com". Two or more of these near the end of a message is a
# signature block, even without a "--" delimiter — plenty of mail clients don't insert
# one. Dropped wholesale from the first such line, rather than line-by-line, because a
# job title line ("Head of Development") sitting between them is not itself contact
# detail but is still part of the block and must go with it.
CONTACT_LINE = re.compile(
    r"(?im)^\s*(?:t|tel|cell|mob|mobile|office|o|f|fax|w|web|website|e|email|a|address)\s*[:|]\s*\S"
)

# ---------------------------------------------------------------------------
# 3. Third-party quoted prose and machine log spam
# ---------------------------------------------------------------------------

# A `Name:` label followed by an opening double quote is FJ quoting somebody else's
# email verbatim. Observed in the wild carrying a stranger's "Kind regards / Hope"
# sign-off — which, ingested, would teach the profile the wrong sign-off entirely.
ATTRIB_QUOTE = re.compile(r"(?m)^\s*[A-Z][\w .'-]{0,30}:\s*\n?\s*\"", re.M)
BLOCK_QUOTE_SPAN = re.compile(r"\"[^\"]{120,}\"", re.DOTALL)

# A ticket about a rendering/formatting BUG routinely pastes sample or placeholder
# copy purely as test payload ("Copy pasted for your convenience:", "lorem ipsum").
# That payload is demonstrably not FJ's own prose even though it carries no quote marks
# and no markdown heading — the two structural signals strip_third_party otherwise
# relies on. Everything from the first such marker onward is dropped, keeping only
# FJ's own framing before it.
PASTE_MARKER = re.compile(
    r"(?im)^\s*(?:copy[- ]?pasted?\s+for\s+your\s+convenience|"
    r"copy[- ]?paste\s+ready|sample\s+(?:text|copy)|placeholder\s+(?:text|copy)|"
    r"lorem\s+ipsum|test\s+(?:text|copy|content))\s*:?\s*$"
)

LOG_LINE = re.compile(
    r"^\s*(?:"
    r"\[[\w.-]+\]|"                                    # [Nest] [FarmRisksTaskRunner]
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}|"               # ISO timestamp
    r"\d{1,2}/\d{1,2}/\d{2,4},?\s+\d{1,2}:\d{2}|"      # US timestamp
    r"(?:ERROR|WARN|WARNING|INFO|DEBUG|VERBOSE|TRACE|FATAL)\b|"
    r"at\s+[\w.$<>]+\([^)]*\)|"                        # stack frame
    r"(?:[A-Za-z]:\\|/)[\w./\\-]+:\d+"                 # file:line
    r")"
)
MD_HEADING = re.compile(r"(?m)^#{1,6} \S")


def strip_quoted_chain(text: str) -> tuple[str, str, bool]:
    """Split into (FJ's part, context, was_stripped).

    The removed chain is not discarded: it becomes the `context` field describing the
    situation FJ was responding to. Without that, reconstructing a held-out item for the
    evaluation would require re-fetching every message.
    """
    earliest = len(text)
    for pat in QUOTE_MARKERS:
        m = pat.search(text)
        if m and m.start() < earliest:
            earliest = m.start()
    if earliest >= len(text):
        return text, "", False
    return text[:earliest].rstrip(), re.sub(r"\s+", " ", text[earliest:]).strip()[:400], True


def strip_third_party(text: str) -> tuple[str, list[str], int]:
    """Remove attributed quotes and log spam. Returns (text, flags, removed_lines)."""
    flags: list[str] = []

    m = PASTE_MARKER.search(text)
    if m:
        text = text[:m.start()].rstrip()
        flags.append("paste_marker_truncated")

    m = MD_HEADING.search(text)
    if m and len(MD_HEADING.findall(text)) >= 2:
        # Two or more markdown headings means a pasted document, not a typed message.
        # FJ's own framing is whatever precedes the first heading.
        text = text[:m.start()].rstrip()
        flags.append("pasted_doc_removed")

    m = ATTRIB_QUOTE.search(text)
    if m:
        text = text[:m.start()].rstrip()
        flags.append("attributed_quote_removed")

    text, n = BLOCK_QUOTE_SPAN.subn(" [quote] ", text)
    if n:
        flags.append("long_quote_removed")

    lines = text.split("\n")
    kept, removed = [], 0
    prev_shape = None
    repeat = 0
    for line in lines:
        if LOG_LINE.match(line):
            removed += 1
            continue
        # Collapse log spam that lacks a recognisable prefix by detecting runs of
        # near-identical lines (same length bucket and same first three words).
        shape = (len(line) // 20, " ".join(line.split()[:3]).lower())
        if line.strip() and shape == prev_shape:
            repeat += 1
            if repeat >= 2:
                removed += 1
                continue
        else:
            repeat = 0
        prev_shape = shape if line.strip() else None
        kept.append(line)
    if removed:
        flags.append("log_lines_removed")
    return "\n".join(kept), flags, removed


def drop_contact_block(text: str) -> str:
    """Drop a trailing signature block even when there is no '--' delimiter.

    Requires 2+ contact-shaped lines within the last 8 non-blank lines before cutting,
    so a single stray "Website: ..." mention mid-message is not mistaken for a
    signature. Cuts from the FIRST contact line onward, which also removes the name and
    job-title lines that sit inside the same block.
    """
    lines = text.split("\n")
    tail_start = max(0, len(lines) - 8)
    hits = [i for i in range(tail_start, len(lines)) if CONTACT_LINE.match(lines[i])]
    if len(hits) < 2:
        return text
    return "\n".join(lines[:hits[0]]).rstrip()


def harvest_signoff(text: str) -> tuple[str, str]:
    m = SIG_DELIM.search(text)
    if m:
        text = text[:m.start()].rstrip()
    text = drop_contact_block(text)
    for pat in FOOTER_PATTERNS:
        text = pat.sub("", text).rstrip()
    signoff = ""
    lines = [l for l in text.split("\n")]
    # Walk backwards past trailing blanks and name/title lines to find the sign-off.
    # A name-or-title line is short and doesn't end in sentence punctuation — using
    # str.istitle() here was too strict (it rejects "Head of Development" because "of"
    # isn't capitalised) and left name/title lines sitting after the real sign-off.
    for idx in range(len(lines) - 1, max(-1, len(lines) - 8), -1):
        candidate = lines[idx].strip()
        if not candidate:
            continue
        m2 = SIGNOFF_LINE.match(candidate)
        if m2:
            signoff = m2.group(1).strip()
            lines = lines[:idx]
            break
        if len(candidate.split()) <= 5 and not candidate.endswith((".", "!", "?", ":")):
            continue  # a bare name or job-title line above the sign-off
        break
    return "\n".join(lines).rstrip(), signoff


GREETING_SALUTATION = re.compile(
    r"(?i)^\s*(hi+|hey+|hello+|morning|good morning|good afternoon|afternoon|howzit|"
    r"dear|hi there|hey there|ja|yo|heya)\b"
)


def harvest_greeting(text: str) -> tuple[str, str]:
    """Return (remaining text, salutation only).

    A recipient's first name is never voice signal and cannot be pre-enumerated the
    way colleague and client names can — the entity map only knows names FJ mentions
    to a third party, not every external contact he writes to. So the name portion is
    dropped unconditionally rather than relying on the entity map to catch it; only the
    salutation word ("Hi", "Morning", "Howzit") is kept for the greeting inventory.
    """
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        if GREETING_LINE.match(line):
            m = GREETING_SALUTATION.match(line.strip())
            salutation = m.group(1).strip().title() if m else ""
            return "\n".join(lines[idx + 1:]).lstrip(), salutation
        break
    return text, ""


# ---------------------------------------------------------------------------
# 4. Slack / Asana normalisation and noise tokens
# ---------------------------------------------------------------------------

SLACK_USER = re.compile(r"<@(U[A-Z0-9]+)(?:\|([^>]*))?>")
SLACK_CHANNEL = re.compile(r"<#C[A-Z0-9]+\|([^>]*)>")
SLACK_LINK_LABEL = re.compile(r"<(https?://[^|>]+)\|([^>]+)>")
SLACK_LINK = re.compile(r"<(https?://[^>]+)>")
SLACK_SPECIAL = re.compile(r"<!(here|channel|everyone)>")
EMOJI_CODE = re.compile(r":[a-z0-9_+-]{2,}:")

URL = re.compile(r"https?://\S+")
WIN_PATH = re.compile(r"[A-Za-z]:[\\/][^\s\"'<>|]+")
POSIX_PATH = re.compile(r"(?<![\w.])/(?:[\w.-]+/)+[\w.-]+")
CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]{20,}`")
LONG_ID = re.compile(r"\b[0-9a-f]{16,}\b|\b[A-Za-z0-9_-]{32,}\b")
IP_ADDR = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
# Tolerates parenthesised country codes and dash/space-separated groups, e.g.
# "(+27) 10 900-2213" or "083 233 6448" — the plain \+27\d{9} form missed both,
# which is how a real signature-block phone number almost reached the corpus.
SA_PHONE = re.compile(r"(?:\(?\+27\)?[\s.-]?|\b0)\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b")
MONEY = re.compile(r"\bR\s?\d[\d ,.]{2,}")
SECRET = re.compile(r"(?i)(?:api[_-]?key|bearer|token|password|secret)\s*[:=]\s*\S+")


def normalise(text: str, source: str, self_id: str) -> tuple[str, Counter]:
    counts: Counter = Counter()

    if source == "slack":
        text = SLACK_SPECIAL.sub(r"@\1", text)
        text = SLACK_USER.sub(lambda m: "@me" if m.group(1) == self_id else "@person", text)
        text = SLACK_CHANNEL.sub(r"#\1", text)
        text = SLACK_LINK_LABEL.sub(r"\2", text)
        text = SLACK_LINK.sub(" [link] ", text)
        counts["emoji"] = len(EMOJI_CODE.findall(text))
        text = EMOJI_CODE.sub(" :emoji: ", text)

    def sub(pattern, token, key):
        nonlocal text
        text, n = pattern.subn(token, text)
        counts[key] += n

    sub(CODE_FENCE, " [code] ", "code_blocks")
    sub(INLINE_CODE, " [code] ", "code_blocks")
    sub(SECRET, " [SECRET] ", "redactions")
    sub(EMAIL, " [EMAIL] ", "redactions")
    sub(SA_PHONE, " [PHONE] ", "redactions")
    sub(MONEY, " R[AMOUNT] ", "redactions")
    sub(URL, " [link] ", "urls")
    sub(WIN_PATH, " [path] ", "paths")
    sub(POSIX_PATH, " [path] ", "paths")
    sub(IP_ADDR, " [id] ", "ids")
    sub(LONG_ID, " [id] ", "ids")

    text = text.replace("​", "").replace(" ", " ")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(), counts


# ---------------------------------------------------------------------------
# 5. PII substitution from the entity map
# ---------------------------------------------------------------------------

def build_entity_patterns(entity_map: dict) -> list[tuple[re.Pattern, str]]:
    """Longest alias first, so 'Dale Campbell' is replaced before bare 'Dale'.

    Placeholders are stable per person rather than random, so n-gram analysis still sees
    a consistent token and "asked [COLLEAGUE_1] to" remains a countable pattern.
    """
    pairs: list[tuple[str, str]] = []
    for group in ("colleagues", "clients", "employer"):
        for placeholder, aliases in (entity_map.get(group) or {}).items():
            for alias in aliases:
                pairs.append((alias, placeholder))
    for alias in (entity_map.get("self") or {}).get("aliases", []):
        pairs.append((alias, entity_map["self"]["placeholder"]))
    pairs.sort(key=lambda p: -len(p[0]))
    # Always case-insensitive. An earlier version matched short aliases case-sensitively
    # to limit false positives, which leaked "samac", "brave" and "fj" straight into the
    # corpus. Word boundaries are what prevent over-matching; letter case never did.
    # Over-redaction is a cosmetic problem, under-redaction is a privacy breach — so the
    # trade is deliberately one-sided, and ALIAS_HITS makes any over-reach visible.
    return [(re.compile(rf"\b{re.escape(a)}\b", re.IGNORECASE), ph) for a, ph in pairs]


ALIAS_HITS: Counter = Counter()


def scrub_entities(text: str, patterns: list[tuple[re.Pattern, str]]) -> tuple[str, int]:
    total = 0
    for pat, placeholder in patterns:
        text, n = pat.subn(placeholder, text)
        if n:
            ALIAS_HITS[f"{pat.pattern} -> {placeholder}"] += n
        total += n
    return text, total


# ---------------------------------------------------------------------------
# 6. Contamination screen
# ---------------------------------------------------------------------------

EM_DASH = re.compile(r"[—–]|(?<= )-{2}(?= )")


def ai_contamination(text: str) -> tuple[bool, dict]:
    """Flag text that statistically reads as model-generated.

    Two signals together, because either alone has too many false positives: a high
    em-dash rate, and unnaturally uniform sentence lengths (low burstiness). Human
    writing is bursty; model prose is metronomic. Calibration point measured locally:
    an AI-written SKILL.md in this repo scored 19.7 em dashes per 1,000 words, against
    0-2 for human technical prose.
    """
    wc = word_count(text)
    lengths = sentence_lengths(text)
    em_rate = (len(EM_DASH.findall(text)) / wc * 1000) if wc else 0.0
    burst = (statistics.stdev(lengths) / statistics.fmean(lengths)) if len(lengths) > 2 and statistics.fmean(lengths) else 1.0
    metrics = {"em_dash_per_1000": round(em_rate, 2), "burstiness": round(burst, 3), "words": wc}
    # Require enough text for the statistics to mean anything.
    suspect = wc >= 60 and em_rate > 8.0 and burst < 0.35
    return suspect, metrics


# ---------------------------------------------------------------------------
# 7. Driver
# ---------------------------------------------------------------------------

MIN_WORDS = {
    "internal_chat": 8,
    "client_email": 20,
    "internal_email": 20,
    "ticket_spec": 20,
    "agent_instruction": 15,
    "longform_doc": 40,
    "internal_doc": 40,
    "commit": 3,
}
MAX_WORDS_TYPED = 400  # above this, an item is a paste, not a message


def process(item: dict, patterns, self_id: str) -> tuple[dict | None, str]:
    source = item.get("source", "")
    register = item.get("register", "")
    text = item.get("text") or ""
    flags = list(item.get("flags") or [])
    counts = Counter(item.get("counts") or {})
    context = item.get("context") or ""

    text, had_bq = html_to_text(text)
    if had_bq:
        flags.append("html_blockquote_dropped")

    if source in ("gmail",):
        text, ctx, stripped = strip_quoted_chain(text)
        if stripped:
            flags.append("quote_stripped")
            context = context or ctx
        text, signoff = harvest_signoff(text)
        text, greeting = harvest_greeting(text)
    else:
        signoff = item.get("signoff") or ""
        greeting = item.get("greeting") or ""

    text, tp_flags, _ = strip_third_party(text)
    flags.extend(tp_flags)

    text, ncounts = normalise(text, source, self_id)
    counts.update(ncounts)

    text, redactions = scrub_entities(text, patterns)
    counts["redactions"] += redactions
    context, _ = scrub_entities(context, patterns)
    greeting, _ = scrub_entities(greeting, patterns)

    wc = word_count(text)
    if wc < MIN_WORDS.get(register, 15):
        return None, "too_short"
    if wc > MAX_WORDS_TYPED:
        flags.append("over_length_excluded")
        return None, "over_length"

    suspect, metrics = ai_contamination(text)
    if suspect:
        return None, "ai_suspect"

    item.update({
        "text": text,
        "context": context,
        "greeting": greeting,
        "signoff": signoff,
        "words": wc,
        "flags": sorted(set(flags)),
        "counts": dict(counts),
        "metrics": metrics,
    })
    return item, "kept"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--entity-map", required=True)
    ap.add_argument("--self-id", default="U0E0VN9T6")
    ap.add_argument("--holdout-salt", default="fj-voice-v1")
    args = ap.parse_args()

    entity_map = json.loads(pathlib.Path(args.entity_map).read_text(encoding="utf-8"))
    patterns = build_entity_patterns(entity_map)
    raw_dir, out_dir = pathlib.Path(args.raw), pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = {"per_source": {}, "reasons": Counter(), "flags": Counter(), "ai_suspect_ids": []}
    # (original filename stem, item) pairs. Writing is deferred until after the global
    # dedup pass below, so corpus/ is generated exactly once per run from a single
    # source of truth — an in-place rewrite keyed on the wrong field (filename stem vs.
    # item["source"]) previously wiped every sharded file (gmail_1..6, slack_a/b) down
    # to empty, and the bug was invisible until stats.md was actually read.
    processed: list[tuple[str, dict]] = []

    for path in sorted(raw_dir.glob("*.jsonl")):
        if path.name == "entity_map.json":
            continue
        kept: list[dict] = []
        reasons: Counter = Counter()
        for line in path.open(encoding="utf-8", errors="replace"):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                reasons["bad_json"] += 1
                continue
            result, reason = process(item, patterns, args.self_id)
            reasons[reason] += 1
            report["reasons"][reason] += 1
            if reason == "ai_suspect":
                report["ai_suspect_ids"].append(item.get("id"))
            if result:
                digest = hashlib.sha1((result["id"] + args.holdout_salt).encode()).hexdigest()
                result["holdout"] = int(digest, 16) % 10 == 0
                for f in result["flags"]:
                    report["flags"][f] += 1
                kept.append(result)
                processed.append((path.stem, result))

        report["per_source"][path.stem] = {
            "kept": len(kept),
            "words": sum(i["words"] for i in kept),
            "reasons": dict(reasons),
        }

    # Global content dedup, across sources and across gatherer runs. A retried gather
    # (e.g. after a spend-limit interruption) can re-pull the same physical email or
    # Slack message under a fresh id, and counting it twice would silently inflate that
    # item's phrasing in every downstream frequency count.
    seen_hashes: set[str] = set()
    dupes = 0
    by_file: dict[str, list[dict]] = {}
    all_kept: list[dict] = []
    for stem, item in processed:
        digest = hashlib.sha1(re.sub(r"\s+", " ", item["text"].lower()).encode()).hexdigest()
        if digest in seen_hashes:
            dupes += 1
            continue
        seen_hashes.add(digest)
        by_file.setdefault(stem, []).append(item)
        all_kept.append(item)
    report["cross_run_duplicates_dropped"] = dupes

    for path in raw_dir.glob("*.jsonl"):
        target = out_dir / path.name
        with target.open("w", encoding="utf-8") as fh:
            for item in by_file.get(path.stem, []):
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    by_register: Counter = Counter()
    words_by_register: Counter = Counter()
    for item in all_kept:
        by_register[item["register"]] += 1
        words_by_register[item["register"]] += item["words"]

    report["reasons"] = dict(report["reasons"])
    report["flags"] = dict(report["flags"])
    report["by_register"] = {
        r: {"items": by_register[r], "words": words_by_register[r],
            "low_confidence": words_by_register[r] < 2500}
        for r in sorted(by_register)
    }
    report["total_items"] = len(all_kept)
    report["total_words"] = sum(i["words"] for i in all_kept)
    report["holdout_items"] = sum(1 for i in all_kept if i["holdout"])
    total_seen = sum(report["reasons"].values()) or 1
    report["ai_contamination_rate"] = round(report["reasons"].get("ai_suspect", 0) / total_seen, 4)
    # Per-alias hit counts let a human spot over-redaction (a common word swallowed as a
    # client name) without reading any corpus text.
    report["alias_hits"] = dict(ALIAS_HITS.most_common())

    (out_dir / "scrub_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
