#!/usr/bin/env python3
"""Extract FJ's own typed prompts from Claude Code session transcripts.

This is the cheapest high-signal source in the corpus: local, free, rate-limit-free,
and provably authored by FJ. It covers a register nothing else does — terse imperative
instruction-giving.

The filtering is the whole value here. A raw session transcript is mostly *not* FJ:
it contains tool results, system reminders, compaction summaries written by Claude, and
— in `subagents/` directories — "user" messages that are actually Claude prompting
Claude. Every one of those would poison the corpus while looking superficially like
user input, so each gets an explicit exclusion below.

Usage:
    python gather_sessions.py --projects-dir ~/.claude/projects --out raw/sessions.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from datetime import datetime, timezone

# Text that identifies a "user" record as machine-generated rather than typed by FJ.
# Ordered roughly by how often each fires in practice.
MACHINE_PREFIXES = (
    "Caveat:",
    "This session is being continued from a previous conversation",
    "<",  # system-reminder, command-name, local-command-stdout, etc.
)
MACHINE_SUBSTRINGS = ("system-reminder", "<command-name>", "<local-command-stdout>")

CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
INDENTED_BLOCK = re.compile(r"(?m)^(?: {4}|\t)\S.*(?:\n(?: {4}|\t).*)*")
WIN_PATH = re.compile(r"[A-Za-z]:[\\/][^\s\"'<>|]+")
AT_PATH = re.compile(r"@[\w./\\-]+\.\w+")
POSIX_PATH = re.compile(r"(?<![\w.])/(?:[\w.-]+/)+[\w.-]+")
URL = re.compile(r"https?://\S+")
LONG_ID = re.compile(r"\b[0-9a-f]{16,}\b|\b[A-Za-z0-9_-]{32,}\b")


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def tokenise_noise(text: str) -> tuple[str, dict[str, int]]:
    """Replace machine-ish spans with counted tokens.

    Density of code and paths is itself a voice trait — FJ pasting a stack trace is
    information about how he works — so these are counted rather than silently dropped.
    Leaving them inline instead would wreck the sentence-length statistics, since a
    40-line traceback reads as one enormous sentence.
    """
    counts = {"code_blocks": 0, "paths": 0, "urls": 0, "ids": 0}

    def sub(pattern, token, key):
        nonlocal text
        text, n = pattern.subn(token, text)
        counts[key] += n

    sub(CODE_FENCE, " [code] ", "code_blocks")
    sub(INDENTED_BLOCK, " [code] ", "code_blocks")
    sub(URL, " [link] ", "urls")
    sub(AT_PATH, " [path] ", "paths")
    sub(WIN_PATH, " [path] ", "paths")
    sub(POSIX_PATH, " [path] ", "paths")
    sub(LONG_ID, " [id] ", "ids")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(), counts


def extract_text(message: dict) -> str | None:
    """Pull FJ's typed text out of a message record, or None if it isn't his.

    A list-shaped `content` containing any tool_result block is a tool response the
    harness injected under the "user" role. Those are not FJ's words and must be
    dropped whole rather than partially salvaged.
    """
    content = message.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return None
    parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    return "\n".join(p for p in parts if p) or None


def is_machine(text: str) -> bool:
    stripped = text.lstrip()
    if stripped.startswith(MACHINE_PREFIXES):
        return True
    head = stripped[:200]
    return any(s in head for s in MACHINE_SUBSTRINGS)


def load_pasted_blocks(history_path: pathlib.Path) -> set[str]:
    """Collect pasted content so it can be subtracted from prompt text.

    Pasted blocks are usually someone else's prose (an error message, a spec, a
    colleague's email). Counting them as FJ's writing would be the single biggest
    source of contamination in this source.
    """
    blocks: set[str] = set()
    if not history_path.exists():
        return blocks
    with history_path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            pasted = rec.get("pastedContents") or {}
            if isinstance(pasted, dict):
                for entry in pasted.values():
                    if isinstance(entry, dict) and entry.get("content"):
                        blocks.add(entry["content"].strip())
                    elif isinstance(entry, str):
                        blocks.add(entry.strip())
    return blocks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--projects-dir", default=str(pathlib.Path.home() / ".claude" / "projects"))
    ap.add_argument("--history", default=str(pathlib.Path.home() / ".claude" / "history.jsonl"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-words", type=int, default=15)
    ap.add_argument("--holdout-salt", default="fj-voice-v1")
    args = ap.parse_args()

    projects = pathlib.Path(args.projects_dir)
    if not projects.exists():
        print(f"error: {projects} does not exist", file=sys.stderr)
        return 1

    pasted = load_pasted_blocks(pathlib.Path(args.history))
    seen_hashes: set[str] = set()
    kept: list[dict] = []
    stats = {
        "files_scanned": 0,
        "files_skipped_subagent": 0,
        "user_records": 0,
        "dropped_tool_result": 0,
        "dropped_machine": 0,
        "dropped_meta": 0,
        "dropped_short": 0,
        "dropped_pasted": 0,
        "dropped_duplicate": 0,
    }

    for path in sorted(projects.rglob("*.jsonl")):
        # Subagent transcripts contain Claude-authored prompts under the "user" role.
        # Verified: their first "user" message is an agent-written research brief.
        if "subagents" in path.parts:
            stats["files_skipped_subagent"] += 1
            continue
        stats["files_scanned"] += 1
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("type") != "user":
                    continue
                stats["user_records"] += 1
                if rec.get("isMeta"):
                    stats["dropped_meta"] += 1
                    continue
                text = extract_text(rec.get("message") or {})
                if text is None:
                    stats["dropped_tool_result"] += 1
                    continue
                if is_machine(text):
                    stats["dropped_machine"] += 1
                    continue

                # Subtract pasted blocks before measuring length, so a short prompt
                # wrapped around a long paste is judged on FJ's words alone.
                before = text
                for block in pasted:
                    if len(block) > 40 and block in text:
                        text = text.replace(block, " [pasted] ")
                if text != before:
                    stats["dropped_pasted"] += 1

                text, counts = tokenise_noise(text)
                if word_count(text) < args.min_words:
                    stats["dropped_short"] += 1
                    continue

                digest = hashlib.sha1(re.sub(r"\s+", " ", text.lower()).encode()).hexdigest()
                if digest in seen_hashes:
                    stats["dropped_duplicate"] += 1
                    continue
                seen_hashes.add(digest)

                ts = rec.get("timestamp") or ""
                try:
                    date = datetime.fromisoformat(ts.replace("Z", "+00:00")).date().isoformat()
                except (ValueError, AttributeError):
                    date = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()

                item_id = f"se-{len(kept):04d}"
                holdout = int(hashlib.sha1((item_id + args.holdout_salt).encode()).hexdigest(), 16) % 10 == 0
                kept.append({
                    "id": item_id,
                    "source": "sessions",
                    "register": "agent_instruction",
                    "date": date,
                    "words": word_count(text),
                    "context": "",
                    "greeting": "",
                    "signoff": "",
                    "text": text,
                    "holdout": holdout,
                    "flags": ["pasted_removed"] if "[pasted]" in text else [],
                    "counts": counts,
                })

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for item in kept:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    total_words = sum(i["words"] for i in kept)
    dates = sorted(i["date"] for i in kept)
    summary = {
        **stats,
        "kept": len(kept),
        "total_words": total_words,
        "date_range": [dates[0], dates[-1]] if dates else None,
        "holdout_count": sum(1 for i in kept if i["holdout"]),
        "out": str(out),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
