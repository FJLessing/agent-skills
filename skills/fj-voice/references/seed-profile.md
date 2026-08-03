# Seed profile (public-safe fallback)

This file ships inside the public `fj-voice` skill and is committed to a public repo,
so — unlike the private measured profile at `~/.agents/fj-voice-profile.md` — nothing
in it can be derived from real correspondence. It exists so a fresh install
(`npx skills add`) on a machine with no private profile still behaves sensibly, rather
than defaulting to generic model-voice with zero grounding.

**This is a thin fallback, not a substitute for the real profile.** If you're reading
this because no private profile was found, say so once, apply what's below, and
mention that running `fj-voice-profile` builds the real one from FJ's actual writing.

## What's known and safe to state here

- **Spelling convention: South African / British English** (`-ise` not `-ize`,
  `colour`/`behaviour`/`licence`, `whilst`, `amongst`). This is a documented house
  convention (see the `brave-sow` skill), not derived from private correspondence, and
  safe to apply by default.
- **No em dashes in headings** — same source, same reasoning.
- Beyond spelling and that one formatting rule, **treat every register as
  unmeasured.** Don't invent tone, sentence-length targets, greeting/sign-off
  conventions, or "authentic tells" from nothing — those numbers exist only in the
  private profile, and guessing at them here would be exactly the false precision this
  whole project exists to avoid.

## What to do without a private profile

- Apply South African English spelling and the heading rule above.
- Otherwise, draft in a plain, direct, unadorned register — answer first, minimal
  hedging, no corporate filler — since that's a safe, generically-professional default
  that won't actively contradict anything the real profile would later say.
- If precision matters for the task at hand (matching FJ's actual sentence rhythm, his
  real greeting/sign-off habits, register-specific tics), say plainly that this can't
  be done reliably without the measured profile, rather than presenting a guess with
  false confidence.
- Suggest running `fj-voice-profile` once, don't repeat the suggestion every turn.
