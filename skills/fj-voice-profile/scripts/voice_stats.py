#!/usr/bin/env python3
"""Measure a scrubbed corpus, or check a draft against measured bands. Stdlib only.

Why this exists as a script rather than a model reading the corpus: a model asked for
"mean sentence length across 300 messages" returns a plausible number, not a true one,
and once a plausible number is written into a profile it looks authoritative forever.
Every quantitative claim in the voice profile must originate here.

Everything is computed PER REGISTER and never averaged across them. Chat runs ~8-word
sentences with no sign-off; client email runs ~20 with formal openers. A blended figure
is wrong in both places, so `_all` is reported for reference only and marked as such.

Modes:
    measure  — corpus -> stats.json + stats.md
    compare  — one draft -> pass/fail against a register's bands (exit 1 on failure)

Usage:
    python voice_stats.py measure --corpus CORPUSDIR --out stats.json --md stats.md
    python voice_stats.py compare --text draft.txt --register client_email --profile stats.json
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from textutil import paragraphs, sentence_lengths, split_sentences, word_count, words  # noqa: E402

MIN_WORDS_CONFIDENT = 2500

# --- pattern inventories ----------------------------------------------------

PUNCT = {
    "em_dash": re.compile(r"—"),
    "en_dash": re.compile(r"–"),
    "double_hyphen": re.compile(r"(?<=\w)--(?=\w)|(?<= )--(?= )"),
    "spaced_hyphen": re.compile(r"(?<= )-(?= )"),
    "semicolon": re.compile(r";"),
    "colon": re.compile(r":"),
    "ellipsis": re.compile(r"…|\.\.\."),
    "parenthesis": re.compile(r"\("),
    "exclamation": re.compile(r"!"),
    "question": re.compile(r"\?"),
}

CONTRACTION_PAIRS = [
    ("don't", r"\bdo not\b"), ("doesn't", r"\bdoes not\b"), ("didn't", r"\bdid not\b"),
    ("it's", r"\bit is\b"), ("that's", r"\bthat is\b"), ("there's", r"\bthere is\b"),
    ("i'm", r"\bi am\b"), ("we'll", r"\bwe will\b"), ("i'll", r"\bi will\b"),
    ("can't", r"\bcannot\b|\bcan not\b"), ("won't", r"\bwill not\b"),
    ("isn't", r"\bis not\b"), ("aren't", r"\bare not\b"), ("wasn't", r"\bwas not\b"),
    ("let's", r"\blet us\b"), ("you're", r"\byou are\b"), ("they're", r"\bthey are\b"),
    ("i've", r"\bi have\b"), ("we've", r"\bwe have\b"), ("haven't", r"\bhave not\b"),
    ("i'd", r"\bi would\b"), ("shouldn't", r"\bshould not\b"), ("couldn't", r"\bcould not\b"),
]

# South African English follows British convention. Left = SA/British, right = American.
# This VERIFIES the convention rather than assuming it from the brave-sow skill.
SPELLING_VARIANTS = [
    ("prioritise", "prioritize"), ("optimise", "optimize"), ("organise", "organize"),
    ("realise", "realize"), ("recognise", "recognize"), ("apologise", "apologize"),
    ("customise", "customize"), ("summarise", "summarize"), ("utilise", "utilize"),
    ("categorise", "categorize"), ("finalise", "finalize"), ("minimise", "minimize"),
    ("maximise", "maximize"), ("analyse", "analyze"), ("paralyse", "paralyze"),
    ("licence", "license"), ("defence", "defense"), ("offence", "offense"),
    ("colour", "color"), ("behaviour", "behavior"), ("favour", "favor"),
    ("honour", "honor"), ("labour", "labor"), ("flavour", "flavor"),
    ("centre", "center"), ("metre", "meter"), ("theatre", "theater"),
    ("catalogue", "catalog"), ("dialogue", "dialog"), ("programme", "program"),
    ("judgement", "judgment"), ("cancelled", "canceled"), ("travelled", "traveled"),
    ("modelling", "modeling"), ("labelled", "labeled"), ("enquiry", "inquiry"),
    ("amongst", "among"), ("learnt", "learned"),
    ("towards", "toward"), ("organisation", "organization"), ("optimisation", "optimization"),
    # "whilst" is deliberately NOT paired against plain "while" here: "while" is
    # standard English in both dialects, so counting every occurrence as an
    # Americanism punished writers for using an ordinary word and dragged the
    # compliance score down on a false signal. "whilst" is tracked as presence-only
    # evidence of the SA/British preference in SA_LEXIS below instead.
]

SA_LEXIS = [
    "just now", "now now", "sorted", "chat to", "revert", "kindly", "please advise",
    "as per", "shame", "lekker", "eish", "howzit", "ja", "ag", "shapo", "hectic",
    "sharp", "is it", "hey", "must still", "busy with", "make a plan", "sommer",
    "whilst",
]

HEDGES = [
    "i think", "i guess", "maybe", "probably", "possibly", "might", "could be",
    "sort of", "kind of", "a bit", "just", "quite", "fairly", "i'd say", "not sure",
    "if that makes sense", "i reckon", "perhaps", "somewhat", "i suppose", "ideally",
]
BOOSTERS = [
    "definitely", "absolutely", "really", "very", "super", "massively", "totally",
    "hugely", "completely", "certainly", "obviously", "clearly", "much", "way",
]

# Words a language model reaches for by default. A word only enters the derived
# never-list if it appears ZERO times in a sufficiently large sample of FJ's writing,
# which makes the list evidence-based rather than a matter of taste.
MODEL_FAVOURITES = [
    "delve", "leverage", "robust", "seamless", "streamline", "holistic", "foster",
    "underscore", "pivotal", "testament", "landscape", "unpack", "myriad", "plethora",
    "crucial", "vital", "paramount", "intricate", "nuanced", "multifaceted",
    "ensure", "utilise", "utilize", "facilitate", "endeavour", "commence",
    "deep dive", "circle back", "reach out", "moving forward", "at the end of the day",
    "it's worth noting", "that said", "in today's", "navigate the", "unlock",
    "elevate", "empower", "transformative", "cutting-edge", "game-changer",
    "i hope this email finds you well", "i hope this finds you well",
    "please don't hesitate", "feel free to reach out", "touch base", "synergy",
    "bandwidth", "low-hanging fruit", "move the needle", "boasts", "stands as",
    "serves as", "plays a vital role", "rich tapestry", "realm", "furthermore",
    "moreover", "additionally", "consequently", "notably", "importantly",
]

PASSIVE = re.compile(
    r"\b(?:am|is|are|was|were|be|been|being)\s+(?:\w+ed|written|done|made|given|sent|"
    r"taken|seen|built|shown|held|kept|found|known|set|put|run|brought|caught|left)\b",
    re.I,
)
IMPERATIVE_VERBS = {
    "add", "check", "make", "fix", "run", "use", "look", "give", "send", "write",
    "update", "remove", "create", "review", "let", "keep", "do", "don't", "try",
    "read", "tell", "show", "put", "set", "move", "pull", "push", "build", "deploy",
    "confirm", "walk", "present", "validate", "explain", "help", "start", "stop",
}
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "so", "of", "to", "in", "on",
    "at", "for", "with", "by", "from", "as", "is", "are", "was", "were", "be", "been",
    "being", "am", "it", "its", "this", "that", "these", "those", "i", "you", "he",
    "she", "we", "they", "me", "him", "her", "us", "them", "my", "your", "his",
    "their", "our", "have", "has", "had", "do", "does", "did", "will", "would",
    "can", "could", "should", "may", "might", "must", "not", "no", "yes", "there",
    "here", "what", "when", "where", "who", "how", "why", "all", "any", "some",
    "s", "t", "re", "ve", "ll", "d", "m", "o", "just", "get", "got", "up", "out",
    "about", "into", "than", "too", "very", "also", "now", "one", "two", "like",
}
# Entity-map placeholders (me, us, person_13, colleague_1, client_a, vendor_a, ...)
# survive tokenisation as ordinary word-shaped tokens — they're privacy-safe (the real
# name is already gone) but they're pure noise for lexicon reporting: a redacted name
# sitting where "Dale" used to be tells a reader nothing about how FJ writes, and
# showing up in "top openers" makes the report look broken. Excluded from lexicon/
# opener counting only; word counts and sentence-length stats are unaffected, since a
# placeholder occupies the same grammatical slot the real word did.
PLACEHOLDER_TOKEN = re.compile(r"^(?:me|us|person|colleague|client|vendor)(?:_[a-z0-9]+)?$", re.I)

RULE_OF_THREE = re.compile(r"\b[\w'-]+,\s+[\w'-]+,?\s+and\s+[\w'-]+\b")
CODE_FENCE_RE = re.compile(r"\[code\]|```")
BULLET_RE = re.compile(r"(?m)^\s*[-*•]\s+\S")
NUMLIST_RE = re.compile(r"(?m)^\s*\d+[.)]\s+\S")
BOLD_RE = re.compile(r"\*\*[^*]+\*\*|__[^_]+__")
HEADING_RE = re.compile(r"(?m)^#{1,6} \S")


def _rate(n: int, wc: int) -> float:
    return round(n / wc * 1000, 2) if wc else 0.0


def _pct(n: int, d: int) -> float:
    return round(n / d * 100, 1) if d else 0.0


def _syllables(word: str) -> int:
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1 and not word.endswith(("le", "ee", "ye")):
        n -= 1
    return max(1, n)


def mattr(tokens: list[str], window: int = 1000) -> float:
    """Moving-average type-token ratio.

    Plain TTR falls as a corpus grows, so it cannot be compared between a 4,000-word
    register and a 12,000-word one. MATTR is stable across sizes, which is the whole
    reason per-register lexical diversity is comparable at all here.
    """
    if not tokens:
        return 0.0
    if len(tokens) <= window:
        return round(len(set(tokens)) / len(tokens), 4)
    ratios = [
        len(set(tokens[i:i + window])) / window
        for i in range(0, len(tokens) - window + 1, max(1, window // 10))
    ]
    return round(st.fmean(ratios), 4)


def measure_group(items: list[dict]) -> dict:
    texts = [i["text"] for i in items]
    blob = "\n\n".join(texts)
    low = blob.lower()
    wc = sum(word_count(t) for t in texts)
    toks = [w.lower() for w in words(blob)]

    lengths: list[int] = []
    for t in texts:
        lengths.extend(sentence_lengths(t))
    lengths = [n for n in lengths if n > 0]

    para_sent, single_para = [], 0
    for t in texts:
        for p in paragraphs(t):
            n = len(split_sentences(p))
            if n:
                para_sent.append(n)
                if n == 1:
                    single_para += 1

    out: dict = {
        "items": len(items),
        "words": wc,
        "low_confidence": wc < MIN_WORDS_CONFIDENT,
        "date_range": [min(i["date"] for i in items), max(i["date"] for i in items)] if items else None,
    }

    # --- rhythm ---
    if lengths:
        srt = sorted(lengths)
        mean = st.fmean(lengths)
        sd = st.stdev(lengths) if len(lengths) > 1 else 0.0
        out["rhythm"] = {
            "sentences": len(lengths),
            "mean": round(mean, 2),
            "median": round(st.median(lengths), 2),
            "stdev": round(sd, 2),
            # Burstiness is the single best structural human-vs-model discriminator:
            # human writing varies sentence length, model prose is metronomic.
            "burstiness": round(sd / mean, 3) if mean else 0.0,
            "p10": srt[int(0.10 * (len(srt) - 1))],
            "p90": srt[int(0.90 * (len(srt) - 1))],
            "fragment_rate_pct": _pct(sum(1 for n in lengths if n < 8), len(lengths)),
            "runon_rate_pct": _pct(sum(1 for n in lengths if n > 35), len(lengths)),
            "words_per_item_mean": round(wc / len(items), 1) if items else 0,
            "words_per_item_p10": sorted(word_count(t) for t in texts)[int(0.10 * (len(texts) - 1))] if texts else 0,
            "words_per_item_p90": sorted(word_count(t) for t in texts)[int(0.90 * (len(texts) - 1))] if texts else 0,
        }
    if para_sent:
        out["paragraphs"] = {
            "sentences_per_paragraph_mean": round(st.fmean(para_sent), 2),
            "sentences_per_paragraph_median": round(st.median(para_sent), 1),
            "single_sentence_paragraph_pct": _pct(single_para, len(para_sent)),
        }

    # --- punctuation ---
    out["punctuation_per_1000w"] = {k: _rate(len(p.findall(blob)), wc) for k, p in PUNCT.items()}
    if lengths:
        out["punctuation_per_1000w"]["question_pct_of_sentences"] = _pct(
            sum(1 for s in split_sentences(blob) if s.rstrip().endswith("?")), len(lengths))

    # --- contractions ---
    c_used, c_short, c_long = Counter(), 0, 0
    for short, long_re in CONTRACTION_PAIRS:
        n_s = len(re.findall(rf"\b{re.escape(short)}", low))
        n_l = len(re.findall(long_re, low))
        c_short += n_s
        c_long += n_l
        if n_s:
            c_used[short] = n_s
    out["contractions"] = {
        "ratio": round(c_short / (c_short + c_long), 3) if (c_short + c_long) else None,
        "per_1000w": _rate(c_short, wc),
        "used": dict(c_used.most_common(12)),
    }

    # --- spelling ---
    sa_hits, us_hits, offenders = 0, 0, Counter()
    for sa, us in SPELLING_VARIANTS:
        n_sa = len(re.findall(rf"\b{sa}", low))
        n_us = len(re.findall(rf"\b{us}", low))
        sa_hits += n_sa
        us_hits += n_us
        if n_us:
            offenders[us] = n_us
    out["spelling"] = {
        "sa_british_hits": sa_hits,
        "american_hits": us_hits,
        # None rather than a fake 1.0 when there is no evidence either way.
        "sa_compliance": round(sa_hits / (sa_hits + us_hits), 3) if (sa_hits + us_hits) else None,
        "american_tokens_found": dict(offenders.most_common()),
    }
    out["sa_lexis_per_1000w"] = {
        p: _rate(len(re.findall(rf"\b{re.escape(p)}\b", low)), wc)
        for p in SA_LEXIS if re.search(rf"\b{re.escape(p)}\b", low)
    }

    # --- stance ---
    hedge_n = sum(len(re.findall(rf"\b{re.escape(h)}\b", low)) for h in HEDGES)
    boost_n = sum(len(re.findall(rf"\b{re.escape(b)}\b", low)) for b in BOOSTERS)
    sents = split_sentences(blob)
    imp = sum(1 for s in sents if (words(s) or [""])[0].lower().strip("'") in IMPERATIVE_VERBS)
    i_n = len(re.findall(r"\bi\b", low))
    we_n = len(re.findall(r"\bwe\b", low))
    out["stance"] = {
        "hedges_per_1000w": _rate(hedge_n, wc),
        "boosters_per_1000w": _rate(boost_n, wc),
        "imperative_opening_pct": _pct(imp, len(sents)),
        "please_per_1000w": _rate(len(re.findall(r"\bplease\b", low)), wc),
        "can_you_per_1000w": _rate(len(re.findall(r"\b(?:can|could) you\b", low)), wc),
        "lets_per_1000w": _rate(len(re.findall(r"\blet'?s\b", low)), wc),
        "i_to_we_ratio": round(i_n / we_n, 2) if we_n else None,
        "passive_per_100_sentences": round(len(PASSIVE.findall(blob)) / len(sents) * 100, 1) if sents else 0.0,
        "_passive_note": "regex approximation, no POS tagger available - treat as directional only",
    }

    # --- formatting ---
    n = len(texts) or 1
    out["formatting"] = {
        "pct_items_with_bullets": _pct(sum(1 for t in texts if BULLET_RE.search(t)), n),
        "pct_items_with_numbered_list": _pct(sum(1 for t in texts if NUMLIST_RE.search(t)), n),
        "pct_items_with_bold": _pct(sum(1 for t in texts if BOLD_RE.search(t)), n),
        "pct_items_with_heading": _pct(sum(1 for t in texts if HEADING_RE.search(t)), n),
        "pct_items_with_code": _pct(sum(1 for t in texts if CODE_FENCE_RE.search(t)), n),
        "lowercase_sentence_start_pct": _pct(
            sum(1 for s in sents if s[:1].islower()), len(sents)),
        "pct_items_ending_with_full_stop": _pct(
            sum(1 for t in texts if t.rstrip().endswith((".", "!", "?"))), n),
    }
    out["rule_of_three_per_1000w"] = _rate(len(RULE_OF_THREE.findall(blob)), wc)

    # --- complexity ---
    if toks and lengths:
        syl = sum(_syllables(w) for w in toks)
        out["complexity"] = {
            "mean_word_length": round(st.fmean(len(w) for w in toks), 2),
            "pct_words_over_6_chars": _pct(sum(1 for w in toks if len(w) > 6), len(toks)),
            "flesch_kincaid_grade": round(
                0.39 * st.fmean(lengths) + 11.8 * (syl / len(toks)) - 15.59, 1),
            "mattr_1000": mattr(toks),
        }

    # --- lexicon ---
    lex_toks = [t if not PLACEHOLDER_TOKEN.match(t) else "∅" for t in toks]
    uni = Counter(w for w in lex_toks if w != "∅" and w not in STOPWORDS and len(w) > 2 and not w.isdigit())
    bi = Counter(" ".join(lex_toks[i:i + 2]) for i in range(len(lex_toks) - 1) if "∅" not in lex_toks[i:i + 2])
    tri = Counter(" ".join(lex_toks[i:i + 3]) for i in range(len(lex_toks) - 2) if "∅" not in lex_toks[i:i + 3])
    openers = Counter(
        " ".join("∅" if PLACEHOLDER_TOKEN.match(w) else w for w in words(s)[:3]).lower()
        for s in sents if words(s)
    )
    openers = Counter({k: v for k, v in openers.items() if "∅" not in k})
    out["lexicon"] = {
        "top_unigrams": dict(uni.most_common(40)),
        "top_bigrams": dict((k, v) for k, v in bi.most_common(60) if v > 1 and any(w not in STOPWORDS for w in k.split()))
        or dict(bi.most_common(20)),
        "top_trigrams": dict((k, v) for k, v in tri.most_common(40) if v > 1),
        "sentence_openers": dict(openers.most_common(25)),
    }
    out["greetings"] = dict(Counter(i["greeting"] for i in items if i.get("greeting")).most_common(15))
    out["signoffs"] = dict(Counter(i["signoff"].lower() for i in items if i.get("signoff")).most_common(15))
    out["pct_items_with_signoff"] = _pct(sum(1 for i in items if i.get("signoff")), n)
    out["pct_items_with_greeting"] = _pct(sum(1 for i in items if i.get("greeting")), n)

    # --- never-list ---
    never, present = [], {}
    for phrase in MODEL_FAVOURITES:
        hits = len(re.findall(rf"\b{re.escape(phrase)}\b", low))
        if hits == 0:
            never.append(phrase)
        else:
            present[phrase] = hits
    out["never_list"] = {
        "derived": sorted(never),
        "actually_used": present,
        "evidence_words": wc,
        # Below the threshold, absence is not evidence of avoidance - it is just a
        # small sample. Publishing a never-list from thin data would forbid words FJ
        # simply had no occasion to use.
        "binding": wc >= 5000,
    }
    return out


def build_stats(corpus_dir: pathlib.Path) -> dict:
    items: list[dict] = []
    for path in sorted(corpus_dir.glob("*.jsonl")):
        for line in path.open(encoding="utf-8", errors="replace"):
            line = line.strip()
            if line:
                items.append(json.loads(line))
    if not items:
        raise SystemExit(f"no corpus items found in {corpus_dir}")

    by_reg: dict[str, list[dict]] = {}
    for i in items:
        by_reg.setdefault(i["register"], []).append(i)

    stats = {
        "_meta": {
            "total_items": len(items),
            "total_words": sum(word_count(i["text"]) for i in items),
            "registers": sorted(by_reg),
            "holdout_items": sum(1 for i in items if i.get("holdout")),
            "sources": dict(Counter(i["source"] for i in items)),
            "note": "Per-register figures are authoritative. _all is a cross-register "
                    "reference only and must never be used as a target.",
        },
        "registers": {r: measure_group(v) for r, v in sorted(by_reg.items())},
        "_all": measure_group(items),
    }
    return stats


# --- markdown rendering -----------------------------------------------------

def render_md(stats: dict) -> str:
    L: list[str] = ["# Voice corpus measurements", ""]
    m = stats["_meta"]
    L += [f"- Items: **{m['total_items']}**, words: **{m['total_words']:,}**",
          f"- Registers: {', '.join(m['registers'])}",
          f"- Sources: {m['sources']}",
          f"- Held out for evaluation: {m['holdout_items']}", "",
          "> Per-register numbers are the authoritative ones. Averaging registers "
          "produces a voice that is wrong everywhere.", ""]

    for reg, s in stats["registers"].items():
        conf = "LOW CONFIDENCE" if s["low_confidence"] else "ok"
        L += [f"## {reg}", "",
              f"`{s['items']} items · {s['words']:,} words · {conf}`",
              f"Date range: {s['date_range'][0]} to {s['date_range'][1]}" if s.get("date_range") else "", ""]
        r = s.get("rhythm")
        if r:
            L += ["| rhythm | value |", "|---|---|",
                  f"| sentence length mean | {r['mean']} |",
                  f"| median | {r['median']} |",
                  f"| stdev | {r['stdev']} |",
                  f"| **burstiness** (sd/mean) | **{r['burstiness']}** |",
                  f"| p10 - p90 | {r['p10']} - {r['p90']} |",
                  f"| fragments (<8w) | {r['fragment_rate_pct']}% |",
                  f"| run-ons (>35w) | {r['runon_rate_pct']}% |",
                  f"| words per item mean | {r['words_per_item_mean']} |",
                  f"| words per item p10-p90 | {r['words_per_item_p10']} - {r['words_per_item_p90']} |", ""]
        p = s["punctuation_per_1000w"]
        L += ["| punctuation /1000w | value |", "|---|---|"]
        for k in ("em_dash", "en_dash", "semicolon", "colon", "ellipsis", "parenthesis", "exclamation", "question"):
            L.append(f"| {k} | {p.get(k, 0)} |")
        L.append("")
        c, sp = s["contractions"], s["spelling"]
        L += [f"- Contraction ratio: **{c['ratio']}** ({c['per_1000w']}/1000w); most used: "
              f"{', '.join(list(c['used'])[:6]) or 'none'}",
              f"- SA/British spelling compliance: **{sp['sa_compliance']}** "
              f"({sp['sa_british_hits']} SA vs {sp['american_hits']} US)"
              + (f" — American tokens found: {sp['american_tokens_found']}" if sp["american_tokens_found"] else ""),
              f"- SA lexis present: {', '.join(list(s['sa_lexis_per_1000w'])[:10]) or 'none detected'}"]
        stc, fmt = s["stance"], s["formatting"]
        L += [f"- Hedges {stc['hedges_per_1000w']}/1000w · boosters {stc['boosters_per_1000w']}/1000w · "
              f"imperative openings {stc['imperative_opening_pct']}% · I:we {stc['i_to_we_ratio']}",
              f"- Passive ≈{stc['passive_per_100_sentences']}/100 sentences (approximate)",
              f"- Formatting: bullets {fmt['pct_items_with_bullets']}% · bold {fmt['pct_items_with_bold']}% · "
              f"headings {fmt['pct_items_with_heading']}% · lowercase starts {fmt['lowercase_sentence_start_pct']}%",
              f"- Rule-of-three triads: {s['rule_of_three_per_1000w']}/1000w",
              f"- Greeting present {s['pct_items_with_greeting']}% · sign-off present {s['pct_items_with_signoff']}%"]
        if s["greetings"]:
            L.append(f"- Greetings: {s['greetings']}")
        if s["signoffs"]:
            L.append(f"- Sign-offs: {s['signoffs']}")
        cx = s.get("complexity")
        if cx:
            L.append(f"- FK grade {cx['flesch_kincaid_grade']} · MATTR {cx['mattr_1000']} · "
                     f"mean word length {cx['mean_word_length']}")
        L += ["", f"- Top openers: {list(s['lexicon']['sentence_openers'])[:10]}",
              f"- Top words: {list(s['lexicon']['top_unigrams'])[:20]}", ""]
        nl = s["never_list"]
        L += [f"- Never-list binding: **{nl['binding']}** ({nl['evidence_words']:,} words of evidence)",
              f"- Model-favourite phrases FJ DOES use: {nl['actually_used'] or 'none'}", ""]
    return "\n".join(L)


# --- compare mode -----------------------------------------------------------

def compare(text: str, register: str, stats: dict) -> tuple[list[dict], bool]:
    reg = stats["registers"].get(register)
    if not reg:
        raise SystemExit(f"register '{register}' not in profile. Available: {list(stats['registers'])}")
    wc = word_count(text)
    lengths = [n for n in sentence_lengths(text) if n > 0]
    low = text.lower()
    checks: list[dict] = []

    def add(name, passed, detail, binding=True):
        checks.append({"assertion": name, "passed": bool(passed), "detail": detail, "binding": binding})

    # SA English: binary and unambiguous, and -ize/-ization is the most reliable model tell.
    offenders = {us: len(re.findall(rf"\b{us}", low)) for _, us in SPELLING_VARIANTS
                 if re.search(rf"\b{us}", low)}
    add("sa_english_compliance", not offenders,
        f"American spellings found: {offenders}" if offenders else "no American spellings")

    r = reg.get("rhythm")
    if r and lengths:
        em = _rate(len(PUNCT["em_dash"].findall(text)), wc)
        band = max(reg["punctuation_per_1000w"].get("em_dash", 0) * 2, 3.0)
        add("em_dash_within_band", em <= band, f"{em}/1000w vs allowed {round(band, 2)}")

        mean = st.fmean(lengths)
        lo, hi = r["mean"] * 0.8, r["mean"] * 1.2
        add("mean_sentence_length_in_band", lo <= mean <= hi,
            f"{round(mean, 1)} vs band {round(lo, 1)}-{round(hi, 1)}")

        if len(lengths) > 2:
            b = st.stdev(lengths) / mean if mean else 0
            add("burstiness_preserved", b >= r["burstiness"] * 0.55,
                f"{round(b, 3)} vs min {round(r['burstiness'] * 0.55, 3)} "
                f"(measured {r['burstiness']}) — catches hitting the mean while being monotone")

        add("length_in_band", r["words_per_item_p10"] * 0.7 <= wc <= r["words_per_item_p90"] * 1.4,
            f"{wc}w vs band {int(r['words_per_item_p10'] * 0.7)}-{int(r['words_per_item_p90'] * 1.4)}")

    nl = reg["never_list"]
    hits = [p for p in nl["derived"] if re.search(rf"\b{re.escape(p)}\b", low)]
    add("no_forbidden_vocabulary", not hits, f"used: {hits}" if hits else "clean",
        binding=nl["binding"])

    triads = _rate(len(RULE_OF_THREE.findall(text)), wc)
    add("no_triads_above_band", triads <= max(reg["rule_of_three_per_1000w"] * 2, 2.0),
        f"{triads}/1000w vs allowed {round(max(reg['rule_of_three_per_1000w'] * 2, 2.0), 2)}")

    # Sign-off discipline. "Kind regards" on a Slack message is an instant tell, so an
    # empty inventory is treated as "this register does not sign off" rather than skipped.
    inventory = set(reg["signoffs"])
    m = SIGNOFF_RE.search(text)
    used = m.group(1).lower() if m else ""
    if inventory:
        add("signoff_in_inventory", (not used) or used in inventory,
            f"used {used!r}, inventory {sorted(inventory)}")
    else:
        add("signoff_in_inventory", not used,
            f"register has no sign-offs on record; found {used!r}" if used else "no sign-off, correct")

    # General, not hardcoded to one register: if this register's corpus essentially
    # never uses a given markdown construct (measured presence under 5%), flag it in a
    # draft. Caught during evaluation: a with-skill ticket_spec draft used bold section
    # headers and "-" bullets that sailed through undetected because this check used
    # to apply only to internal_chat, even though ticket_spec measured 0% for both.
    fmt = reg.get("formatting", {})
    markup_checks = [
        ("bold", BOLD_RE, fmt.get("pct_items_with_bold", 100)),
        ("heading", HEADING_RE, fmt.get("pct_items_with_heading", 100)),
        ("bullet list", BULLET_RE, fmt.get("pct_items_with_bullets", 100)),
    ]
    bad_markup = [name for name, pat, rate in markup_checks if rate < 5.0 and pat.search(text)]
    add("channel_appropriate_markup", not bad_markup,
        f"uses {', '.join(bad_markup)} markdown but this register measures under 5% presence for it" if bad_markup else "clean")

    binding_failures = [c for c in checks if c["binding"] and not c["passed"]]
    return checks, not binding_failures


SIGNOFF_RE = re.compile(
    r"(?im)^\s*(kind regards|warm regards|best regards|regards|thanks so much|many thanks|"
    r"thanks|thank you|cheers|best|all the best|speak soon|chat soon|later|ta)\s*[,.!]?\s*$"
)


def main() -> int:
    # The default Windows console codepage is cp1252 and cannot encode the punctuation
    # this script reports on (em dashes, ellipses). Files are always written UTF-8; this
    # only fixes stdout, so a console encoding can never corrupt a measurement run.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)

    m = sub.add_parser("measure")
    m.add_argument("--corpus", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--md")

    c = sub.add_parser("compare")
    c.add_argument("--text", required=True, help="path to a file, or '-' for stdin")
    c.add_argument("--register", required=True)
    c.add_argument("--profile", required=True)
    c.add_argument("--json", action="store_true")

    args = ap.parse_args()

    if args.mode == "measure":
        stats = build_stats(pathlib.Path(args.corpus))
        pathlib.Path(args.out).write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
        md = render_md(stats)
        if args.md:
            pathlib.Path(args.md).write_text(md, encoding="utf-8")
        print(md)
        return 0

    text = sys.stdin.read() if args.text == "-" else pathlib.Path(args.text).read_text(encoding="utf-8")
    stats = json.loads(pathlib.Path(args.profile).read_text(encoding="utf-8"))
    checks, ok = compare(text, args.register, stats)
    if args.json:
        print(json.dumps({"register": args.register, "passed": ok, "checks": checks}, indent=2))
    else:
        for ch in checks:
            mark = "PASS" if ch["passed"] else ("FAIL" if ch["binding"] else "warn")
            print(f"[{mark}] {ch['assertion']}: {ch['detail']}")
        print(f"\n{'PASS' if ok else 'FAIL'} ({args.register})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
