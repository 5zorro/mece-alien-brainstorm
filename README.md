# mece-alien-brainstorm

A Claude Code skill for brainstorming ideas that are actually new.

Left alone, a language model reproduces the crowd: the dense center of what is already
published. This skill makes it do two things it would not do by default:

1. **Map the obvious ideas exhaustively first (MECE).** It lays out a mutually exclusive,
   collectively exhaustive tree of what any competent person would suggest. That shows
   where the crowd is, and which cells nobody fills.
2. **Search where the people aren't.** A small script measures, across the whole
   OpenAlex research catalog, which topic pairs strong intermediate topics say *should*
   meet, but that few papers and few researchers actually connect. Ideas are undiscovered
   less because they're far from the facts than because they're far from the people.

Each idea it generates is then checked and given exactly one verdict: **Exists** (done under
another name), **Dead** (known not to work), **Real gap**, or **Unverified**.

Ideas behind it: Swanson's ABC literature-based discovery (1986); Sourati & Evans,
"Accelerating science with human-aware artificial intelligence", *Nature Human Behaviour*
(2023); Uzzi et al., "Atypical combinations and scientific impact", *Science* (2013).

## Install

As a Claude Code plugin (Claude Code 2.1.275 or later):

```
/plugin install mece-alien-brainstorm --marketplace 5zorro/mece-alien-brainstorm
```

Or clone this repository and link (or copy) the skill's folder,
`skills/mece-alien-brainstorm`, into your Claude Code skills directory:

```bash
git clone https://github.com/5zorro/mece-alien-brainstorm.git
ln -s "$PWD/mece-alien-brainstorm/skills/mece-alien-brainstorm" ~/.claude/skills/mece-alien-brainstorm
```

On Windows, a directory junction works without admin rights:

```powershell
New-Item -ItemType Junction -Path "$HOME\.claude\skills\mece-alien-brainstorm" -Target "C:\path\to\mece-alien-brainstorm\skills\mece-alien-brainstorm"
```

Then ask Claude for non-obvious or "alien" ideas on a topic, or type `/mece-alien-brainstorm`.

## The gap finder on its own

`skills/mece-alien-brainstorm/scripts/gapfinder.py` needs only Python 3.9+ and its
standard library. From that skill folder:

```bash
python3 scripts/gapfinder.py resolve "omega-3 fatty acids"   # phrase -> OpenAlex topic ids
python3 scripts/gapfinder.py pair T10387 T11330              # inspect one topic pair
python3 scripts/gapfinder.py open T10387 --top 10            # scan for alien partners
python3 scripts/gapfinder.py --json out.json open T10387     # also save full results
```

How `open` works:

1. It takes the seed topic's strongest co-occurring topics as bridges (B), at most two per
   subfield so that one cluster can't dominate.
2. It collects topics strongly linked to those bridges (C) and drops any that already meet
   the seed at or above chance.
3. It verifies the best candidates with exact counts, including how many authors have
   published in both topics.
4. It ranks them by "bridges say these should meet" together with "few papers *and* few
   people connect them".

**Sanity check.** `pair T10387 T11330` (fatty acids × systemic sclerosis/Raynaud's)
reproduces Swanson's classic gap: about 0.19× the chance rate of co-occurrence, 40 authors
spanning both, a blood-coagulation bridge, and the 1989 fish-oil trial for Raynaud's
among the joint papers.

**Limits.**
- Coverage is exhaustive only relative to OpenAlex's ~4,500-topic taxonomy. It can't see
  ideas the taxonomy has no label for.
- Each paper carries at most three topic tags, and the tags are machine-assigned.
- Without an API key, OpenAlex returns only a topic's top 200 neighbours and shares a free
  $0.10/day budget per IP address. The script then works with upper bounds and verifies its
  shortlist exactly. A full scan costs roughly 80-100 calls, under $0.01, and responses are
  cached for 30 days in `~/.cache/mece-alien`.
- A free key (https://openalex.org/settings/api), exported as `OPENALEX_API_KEY`, enables
  full paging and a larger budget.

## What it sends and stores

- `gapfinder.py` sends search phrases and topic ids to the OpenAlex API
  (`api.openalex.org`), plus your `OPENALEX_API_KEY` if you set one. It sends nothing
  else, and nowhere else.
- It caches OpenAlex's responses for 30 days in `~/.cache/mece-alien`, and writes a
  results file only when given `--json`.
- In Phase 4, Claude checks each idea with whatever search tools your session has
  (such as web search).

## Works with

- [slow-thinking](https://github.com/5zorro/slow-thinking): instructions that make an
  agent predict before it tests and switch to slow thinking when its predictions keep
  missing. When none of its candidate explanations survives a check and the question
  has a research literature, it hands off to this skill to look across fields.

## License

Copyright (C) 2026 5zorro

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU Affero General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version (`AGPL-3.0-or-later`). See [LICENSE](LICENSE).

This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the GNU Affero General Public License for more details.
