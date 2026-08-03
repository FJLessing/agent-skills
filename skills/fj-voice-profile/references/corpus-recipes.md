# Corpus extraction recipes

Exact queries and pagination approach per source, plus the anti-bloat flags each one
needs. All of these were validated against real accounts during the first build — the
numbers and gotchas below are empirical, not theoretical.

## Probe first, before spending any budget

1. **Gmail message format.** Call `get_message` on one short known message and check
   what formats exist. As of this writing there is no plaintext-only format — only
   `MINIMAL` (snippet, no body), `FULL_CONTENT` (body + duplicated `htmlBody`), and
   `METADATA_ONLY`. A single `FULL_CONTENT` call on an unbounded thread has been
   measured at 67,000+ characters, enough to exhaust a subagent's context on its own.
   Plan for sharding accordingly (see below).
2. **Slack modifier-only query.** Try `from:<@SELF_USER_ID>` alone, with
   `include_context=false`, `response_format="concise"`, `sort="timestamp"`. If
   accepted, it gives a content-neutral, chronologically-spreadable sample — this
   matters because a keyword-driven search is biased by *content*, and content bias
   becomes voice bias (search for "deploy" and the corpus over-represents FJ's
   deploy-related voice, not his voice generally). If Slack's semantic search is
   disabled on the account (the tool will say so explicitly in an error), keyword +
   modifier search is all that's available — lean on the modifier-only query rather
   than falling back to topical keywords, which would reintroduce the same bias.

## Gmail

Enumerate cheaply first, fetch bodies second — never search and fetch in the same pass.

```
search_threads
  query = "in:sent after:<start> before:<end> smaller:40000
            -subject:(automatic reply) -subject:(out of office)"
  pageSize = 50
  view = "THREAD_VIEW_MINIMAL"
```

`smaller:N` is load-bearing. An earlier attempt used `smaller:15000` combined with
`-has:attachment` and found only a handful of matching threads per window — too
restrictive, since normal correspondence often includes small inline images. Loosening
to `smaller:40000` and dropping the attachment exclusion (attachments don't inflate the
*body* size the enumeration cares about) produced a much richer sample while staying
safely under the ~67,000-character point where a single fetch becomes dangerous.

For each candidate id sent by FJ (check the sender), fetch the body:

```
get_message
  messageId = <id>
  messageFormat = "FULL_CONTENT"
```

**Circuit breaker:** if a single response looks larger than ~40,000-50,000 characters,
stop fetching in that shard, write what's already been collected, and move on. **Append
to disk after every single fetch — never batch to the end.** This is what makes a
mid-run failure (rate limit, spend cap, network error) cost one item instead of the
whole shard; it was validated the hard way when several Gmail gatherers were killed
mid-run by an org-level spend cap and every one of them had already persisted its
partial progress.

**Register tagging by recipient domain:** all recipients on the company's own domains
→ `internal_email`; any external recipient → `client_email`. Don't force a balance
between the two — if internal coordination genuinely happens over Slack rather than
email (checked empirically: one build found 23 client emails and only 1 internal email
across the whole sample), that's a real fact about the person's communication habits,
not a sampling failure to correct for.

**Shard across 4-6 subagents**, each covering a distinct date window (roughly quarterly
slices across the target range), each targeting 8-10 messages. This spreads the sample
across time rather than over-sampling one busy period, and keeps any single subagent's
context budget small even if a body runs long.

## Slack

```
slack_search_public_and_private
  query = "from:<@SELF_USER_ID> before:YYYY-MM-DD"    (or bare, if modifier-only works)
  include_context = false
  response_format = "concise"
  sort = "timestamp"
  sort_dir = "desc"
  limit = 20   (hard cap per call)
```

`include_context=false` and `response_format="concise"` are mandatory — the defaults
dump roughly 20 surrounding messages per hit and will exhaust a subagent's context
budget on a handful of results.

Walk multiple `before:` date windows (roughly bimonthly slices) rather than paginating
from "now" alone — sorting by recency from today samples one busy period and calls it
the person's general voice. Shard across 2 subagents by rough half-of-range, each
covering ~6 windows with up to 2 pages (40 messages) per window.

Discard messages under 3 words, pure URLs, and bot/automation output; keep everything
else, including very short ones — brevity is real register signal, not noise to filter
out.

## Asana

```
search_tasks
  workspace = "<workspace gid>"
  created_by_any = "me"
  opt_fields = "name,notes,created_at,completed,projects.name,permalink_url"
  sort_by = "created_at"
  sort_ascending = false
  limit = 100
  created_on_after = "<range start>"
  created_on_before = "<window>"
```

**No pagination cursor exists on this tool** — walk it with `created_on_before`
windows instead (quarterly slices work well), and run each window **twice**, once with
`completed=false` and once with `completed=true`. The `completed` filter is unset by
default, and taking only open tickets biases the sample toward recent unfinished work.
Deduplicate by task gid across all calls.

Keep only tasks whose `notes` field exceeds ~120 characters — shorter ones are
titles-with-a-stub and carry no real prose. Record the project name (not the task
title) in the item's `context` field, capped around 200 characters — that's the
situational anchor a later evaluation brief-writer needs, without carrying
task-specific confidential detail.

## Claude Code session prompts (free, local, high-value)

Use the bundled `scripts/gather_sessions.py` rather than reimplementing this — it
already handles the filtering that matters:

```bash
python scripts/gather_sessions.py --out <scratchpad>/raw/sessions.jsonl
```

What it filters out, and why each matters: any transcript under a `subagents/`
directory (those "user" messages are actually another agent prompting a subagent, not
the person typing — verified empirically, not assumed); records with `isMeta` set;
records whose content is a `tool_result` block; text starting with `<` or matching
known harness markers (`Caveat:`, compaction-summary boilerplate); and pasted-content
blocks cross-referenced against `history.jsonl`'s `pastedContents`, since a short
prompt wrapped around a long paste should be judged on the typed words alone.

This register calibrates the invariant core (it's the least self-conscious writing in
the corpus, since there's no human audience being managed) but is **not a register
`fj-voice` ever drafts into** — say this explicitly in the finished profile so a future
reader doesn't mistake "measured" for "a valid drafting target."

## General pagination and sharding principles

- **Shard, don't serialize.** Multiple subagents in parallel, each covering a distinct
  time window or query slice, each writing to its own file. Never have two gatherers
  write to the same file — concurrent appends will interleave and corrupt JSONL
  records.
- **Append after every item, not at the end of a run.** This is the single most
  important resilience property in the whole pipeline — it's what turns "the org hit a
  spend limit mid-run" from "total loss" into "partial, still-usable progress."
  Validated directly during the first build.
- **A gatherer returns counts and paths, never content.** If a gatherer's summary
  contains message text, names, or prose, it has already done the thing this whole
  design exists to prevent — PII reaching a context window that doesn't need it.
