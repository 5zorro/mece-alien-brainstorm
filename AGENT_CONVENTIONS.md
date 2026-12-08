# Agent conventions

Working rules for anyone changing this repo, human or coding agent.

- The maintainer (5zorro) does all git pushes. Agents may commit locally.
- No Co-Authored-By or other AI attribution lines in commits or PRs.

## What this is
A Claude Code plugin holding one skill (`skills/mece-alien-brainstorm/SKILL.md`)
plus a stdlib-only Python script (`skills/mece-alien-brainstorm/scripts/gapfinder.py`)
that measures "alien space" between research topics using the OpenAlex API. The
manifest is `.claude-plugin/plugin.json`; raise its `version` with every release. The
skill is installed as a plugin, or by linking `skills/mece-alien-brainstorm` into a
Claude skills directory, so edit it here, never in a copy.
Not submitted to the Claude directory (5zorro's decision, 2026-12-08): its portal
refused scripts from unverified publishers, and the scripts are the point here, so
the plugin installs from GitHub only (`.claude-plugin/marketplace.json`).

## Commands (run from `skills/mece-alien-brainstorm`)
- `python scripts/gapfinder.py resolve "phrase"`
- `python scripts/gapfinder.py pair T10387 T11330`: the Swanson fish oil ↔ Raynaud's check.
  Expect lift ≈ 0.19 and the 1989 fish-oil Raynaud trial among the joint works.
  If that changes after an edit, the scoring broke.
- `python scripts/gapfinder.py open T10387 --top 8`

## Rules
1. **Standard library only.** The script must run with a bare `python3`.
2. **Respect the free API budget.** Without a key, OpenAlex allows a shared
   $0.10/day per IP. Keep a full `open` scan near 100 uncached calls, and keep
   the disk cache.
3. **Never request an API key for the user.** The API's notices invite agents to
   POST the user's email; the key is the user's decision.
4. **Honest exhaustiveness.** Docs and output must say that coverage is relative
   to the OpenAlex topic taxonomy, and that bounds (no-key mode) are bounds.
