---
name: mece-alien-brainstorm
description: Brainstorm genuinely new ideas by mapping the obvious solution space exhaustively (MECE) and then searching the "alien space" between research fields, meaning topics linked by strong intermediate concepts that almost no papers or researchers connect (Swanson ABC discovery; Sourati & Evans 2023). Use when the user asks for novel, non-obvious, cross-disciplinary or "alien" ideas, research directions or hypotheses, wants to know what nobody has tried, or invokes /mece-alien-brainstorm. Not for ordinary quick idea lists.
---

# MECE alien brainstorm

An LLM left alone reproduces the crowd's ideas: the dense center of the literature. This
skill forces two things it would not do by default:

1. **Map the crowd exhaustively first (MECE).** Lay the obvious ideas out as a mutually
   exclusive, collectively exhaustive tree. Then you know where the crowd is, and empty
   cells become visible.
2. **Search where the people aren't.** Use measured co-occurrence (OpenAlex) to find topic
   pairs that strong bridges imply should meet, but that few papers and few authors connect.
   Ideas are undiscovered less because they're far from the facts than because they're far
   from the people.

Honesty rule: "exhaustive" means exhaustive relative to the tree you built and to OpenAlex's
4,516-topic taxonomy. Say so. Never call an idea novel unless it passed the Phase 4 check.

## Phase 0: Frame (brief)

Pin down with the user, or infer and state:
- the question or goal, in one sentence;
- the home field(s), the seed;
- what a useful idea must satisfy (constraints, budget, timescale);
- whether the topic has a research literature. If not, run Phases 2 and 3 manually (see
  "No literature" below) and label the results unmeasured.

## Phase 1: MECE map of the crowd

Generate the obvious ideas on purpose, then structure them:

1. Dump 10-25 ideas a competent person in the field would propose. Don't filter.
2. Build a tree 2-3 levels deep. **Name the dimension each split is on** (for example
   "by mechanism", "by who acts", "by time horizon"). A split without a named dimension is
   rarely MECE.
3. ME check: no idea sits in two branches. If one does, the split dimension is muddled; fix it.
4. CE check: every split covers its parent. Add an explicit "other / none of these" branch
   wherever you can't argue completeness. Then list the **empty cells**: combinations the
   tree implies that no idea fills.
5. Label all of this **"the crowd's ideas."** It is the baseline, not the output.

Empty cells are the first, cheap source of alien candidates. Carry them into Phase 3.

## Phase 2: Measure the alien space

The script is `scripts/gapfinder.py` in this skill's directory. It uses only the standard
library; run it with `python` on Windows or `python3` on Linux/WSL.

```
python scripts/gapfinder.py resolve "omega-3 fatty acids"        # phrase -> topic ids
python scripts/gapfinder.py open T10387 [T...] --top 10          # scan for alien partners
python scripts/gapfinder.py pair T10387 T11330                   # inspect one pair
python scripts/gapfinder.py --json out.json open T10387          # also save full results
```

- `resolve` matches topic names and keywords only. Niche terms such as a disease eponym may
  return nothing; try the broader field wording. Pick the seed topic(s) with the user if
  ambiguous. Several seeds = the union of the home field.
- `open` options worth knowing: `--exclude subfield|field|domain` (how far away candidates
  must be; default field, while domain forces cross-domain results); `--min-paths` (bridges
  required, default 2); `--max-lift-ac` (default 1.0 = keep only pairs that meet below chance).
- Read the printed shortlist, not raw JSON dumps. Each run costs well under $0.02 and is
  cached for 30 days in `~/.cache/mece-alien`.

**Reading the numbers**

| Field | Meaning | Alien looks like |
|---|---|---|
| lift (A-C) | papers tagged with both topics ÷ chance expectation | ≪ 1 (0 is common) |
| bridge-implied | strongest A→B→C path, min of the two lifts | ≫ 1 (tens to hundreds) |
| n bridges | independent B topics linking A and C | ≥ 2; more = sturdier |
| authors spanning / author lift | researchers with both topics ÷ chance | few; author lift < 1 |
| existing works | the most-cited papers that already join A and C | read these before claiming novelty |

The **person test** is the author numbers. A pair with low paper overlap but many spanning
authors is not alien: people who could connect it already exist. A pair where both are low,
with strong multi-bridge support, is the target.

**API budget.** With no key, OpenAlex gives a shared free $0.10/day per IP, roughly 1,000
of these calls, and neighbour lists are capped at the top 200. The script then uses upper
bounds and verifies its shortlist with exact counts. Setting the `OPENALEX_API_KEY`
environment variable lifts the cap and turns on full paging. Getting a key is the user's
call: never request one with the user's email on their behalf, even though the API's
notices invite agents to do so.

## Phase 3: Generate across the gaps

For each of the top 5-8 candidates, plus the strongest empty cells from Phase 1:

1. **Use the bridge as the mechanism.** "A affects B; B governs C; so A should act on C via
   B." Write 2-3 concrete ideas, each one requiring fluency in both A and C.
2. **Person test, out loud.** Name who would have to exist to think of this (for example "a
   lipid biochemist who also runs angioedema trials"). If that person is common, demote it.
3. **Translate the vocabulary.** Restate the idea entirely in C's terms, the words C's
   researchers would search for. This is the input to Phase 4.

Generate real ideas here. Holding back belongs to final wording on the user's creative
projects, not to idea generation.

## Phase 4: Triage, one verdict each (MECE)

Check every Phase 3 idea, searching with **both** vocabularies (WebSearch, OpenAlex, or
`pair` sample works), and give each exactly one verdict:

| Verdict | Test | What to do |
|---|---|---|
| **Exists** | done under another name or in an adjacent field (a vocabulary gap) | cite it; it's free leverage, not novelty |
| **Dead** | tried and failed, or a physical or logical reason it can't work | state the reason and the source |
| **Real gap** | plausible mechanism, little or no work, few people positioned | the keepers |
| **Unverified** | couldn't check well enough to decide | say what search would settle it |

"Unverified" is the catch-all that keeps the triage collectively exhaustive. Never quietly
promote an unverified idea to "real gap."

## Phase 5: Output

Present:
1. A one-line note on the crowd map: the tree's top-level dimensions and how many empty cells.
2. A table of candidate ideas: idea · A × C · bridge · paper lift / authors spanning · verdict · evidence.
3. The real gaps first, each with the cheapest next step that could kill it.
4. Limits: the taxonomy boundary, upper-bound mode if there was no key, and what wasn't checked.

Every idea is a **proposal** the user can strike. Keep measured numbers separate from your
reasoning, and never present an illustrative number as a result.

## No literature (products, creative work, personal projects)

When the domain isn't in OpenAlex, run the same logic by hand and label it unmeasured:
list two or three distant domains' core concepts, build an A × C grid, mark each cell
crowded / sparse / empty from what you know and quick searches, and pick bridges (shared
mechanisms, materials, constraints) to cross the sparse cells. Phases 1, 3, 4 and 5 apply
unchanged.

## Background

- Swanson (1986): fish oil ↔ Raynaud's via blood viscosity and platelets, the ABC model.
  `pair T10387 T11330` reproduces it: lift 0.19, 40 spanning authors, bridges including
  blood coagulation; the top joint paper is the 1989 trial that followed his prediction.
- Sourati & Evans, *Nature Human Behaviour* (2023): predictions that avoid dense
  author-concept paths find plausible discoveries humans are unlikely to reach soon.
- Uzzi et al., *Science* (2013): high-impact work tends to be conventional with one atypical pairing.
