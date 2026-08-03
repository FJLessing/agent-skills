#!/usr/bin/env python3
"""Shared text utilities for the voice pipeline. Stdlib only.

Sentence segmentation lives here rather than being reimplemented in scrub.py and
voice_stats.py, because it is the single most load-bearing primitive in the whole
pipeline: sentence-length mean, median, p90 and burstiness all derive from it, and a
naive `text.split('.')` inflates sentence counts on informal writing. "e.g. check
staging vs prod at 3 p.m." is one sentence, not five. That error would propagate
invisibly into every measured band and every assertion built on them.

Run `python textutil.py --selftest` to exercise the fixtures.
"""

from __future__ import annotations

import re

# Abbreviations whose trailing period does not end a sentence. Deliberately short —
# each entry is a false-positive source, so only ones that actually occur in business
# and technical writing are included.
ABBREV = {
    "e.g", "i.e", "etc", "vs", "cf", "approx", "no", "vol", "fig", "al",
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "inc", "ltd", "pty", "co",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
    "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
    "a.m", "p.m", "am", "pm", "u.s", "u.k", "s.a",
}

WORD_RE = re.compile(r"\b[\w'’-]+\b", re.UNICODE)
# Candidate boundary: terminal punctuation, optional closing quote/bracket, then space.
_BOUNDARY = re.compile(r"([.!?…]+)([\"'”’)\]]*)(\s+)")
_PLACEHOLDER = re.compile(r"^\[(code|link|path|id|pasted|log|quote|EMAIL|PHONE|SECRET|AMOUNT|REF)\]$")


def words(text: str) -> list[str]:
    """Word tokens, excluding bare placeholder tokens.

    Placeholders stand in for content that was removed (code, links, redacted names).
    Counting them as words would let a message full of pasted code read as long prose.
    """
    return [w for w in WORD_RE.findall(text) if not _PLACEHOLDER.match(f"[{w}]")]


def word_count(text: str) -> int:
    stripped = re.sub(r"\[(code|link|path|id|pasted|log|quote)\]", " ", text)
    return len(WORD_RE.findall(stripped))


def split_sentences(text: str) -> list[str]:
    """Split into sentences, tolerant of informal writing.

    Rules, in order of how much trouble they save:
      * a period after a known abbreviation does not split;
      * a period after a single capital letter (an initial) does not split;
      * a period between digits (3.5, version 2.1) does not split;
      * a newline ends a sentence even without terminal punctuation, because chat
        messages and bullet lists frequently omit the full stop and treating a whole
        Slack message as one sentence would destroy the rhythm statistics.
    """
    if not text or not text.strip():
        return []

    # Bullet and numbered list markers act as hard breaks; without this a list reads
    # as one run-on sentence and inflates p90 dramatically.
    normalised = re.sub(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", "\n", text)

    out: list[str] = []
    for block in re.split(r"\n+", normalised):
        block = block.strip()
        if not block:
            continue
        start = 0
        pos = 0
        while True:
            m = _BOUNDARY.search(block, pos)
            if not m:
                break
            pos = m.end()
            head = block[start:m.start()]
            last = re.split(r"[\s(\[]", head)[-1].lower().rstrip(".")
            if m.group(1) == "." and last in ABBREV:
                continue
            # Single initial, e.g. "F. J. Lessing"
            if m.group(1) == "." and re.fullmatch(r"[A-Za-z]", last):
                continue
            # Decimal or version number: digit . digit
            if m.group(1) == "." and re.search(r"\d$", head) and re.match(r"\s*\d", block[m.end():]):
                continue
            sentence = block[start:pos].strip()
            if sentence:
                out.append(sentence)
            start = pos
        tail = block[start:].strip()
        if tail:
            out.append(tail)
    return [s for s in out if words(s)]


def sentence_lengths(text: str) -> list[int]:
    return [word_count(s) for s in split_sentences(text) if word_count(s) > 0]


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


_FIXTURES = [
    ("Hi Dale, can you check the staging cert? It expired.", 2),
    ("Deploy is blocked e.g. the cert expired. I'll fix it.", 2),
    ("Version 2.1 is out. Upgrade when you can.", 2),
    ("call me at 3 p.m. tomorrow", 1),
    ("yeah that works\nI'll push after standup", 2),
    ("Three things:\n- fix the cert\n- redeploy\n- tell the client", 4),
    ("What about Thursday? Or Friday?! Either works...", 3),
    ("Check [code] then [link] for details.", 1),
    ("", 0),
    ("   \n  ", 0),
    ("No terminal punctuation here", 1),
    ("F. J. Lessing signed it. Done.", 2),
]


def _selftest() -> int:
    failures = 0
    for text, expected in _FIXTURES:
        got = split_sentences(text)
        status = "ok " if len(got) == expected else "FAIL"
        if len(got) != expected:
            failures += 1
        print(f"{status} expected={expected} got={len(got)} :: {text!r}")
        if len(got) != expected:
            for s in got:
                print(f"       -> {s!r}")
    # Placeholders must not count as words: "Check [code] then [link] now" is 3 real
    # words. If this ever returns 5, a message of pasted code reads as long prose.
    print(f"\nword_count('Check [code] then [link] now') = {word_count('Check [code] then [link] now')} (expect 3)")
    if word_count("Check [code] then [link] now") != 3:
        failures += 1
    print(f"{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        raise SystemExit(_selftest())
    print(__doc__)
