#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 5zorro
"""gapfinder: find "alien space" between research topics using OpenAlex.

Alien space = pairs of topics A and C that each have a healthy literature,
are linked through strong intermediate topics B (A-B and B-C co-occur far more
than chance), yet rarely appear together and are rarely worked on by the same
authors. After Swanson's ABC literature-based discovery and Sourati & Evans
(2023), "human-aware" vs "alien" inference.

Exhaustiveness: candidates are drawn from the full OpenAlex topic map
(4,516 topics). It is exhaustive relative to that taxonomy and to what the
API returns. It does not cover ideas the taxonomy has no label for.

Commands
  resolve "free text"          find topic ids for a phrase
  pair  T_A T_C                 examine one A-C pair: gap, authors, bridges
  open  T_A [T_A2 ...]          scan for alien partners C of seed topic(s) A

Stdlib only. Set OPENALEX_API_KEY for full paging and a bigger daily budget;
without it the script still works (top-200 neighbour lists, upper bounds).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.openalex.org"
UA = "mece-alien-brainstorm/0.1 (gapfinder.py)"
CACHE_DIR = Path(os.environ.get("MECE_ALIEN_CACHE", Path.home() / ".cache" / "mece-alien"))
CACHE_TTL = 30 * 86400
KEY = os.environ.get("OPENALEX_API_KEY", "").strip()

STATS = {"requests": 0, "cached": 0, "cost_usd": 0.0}


# ---------------------------------------------------------------- HTTP ------
def get(path: str, params: dict | None = None, cache: bool = True) -> dict:
    params = dict(params or {})
    qs = urllib.parse.urlencode(params, safe=":|!,*<>")
    ckey = hashlib.sha1(f"{path}?{qs}".encode()).hexdigest()
    cfile = CACHE_DIR / f"{ckey}.json"
    if cache and cfile.exists() and time.time() - cfile.stat().st_mtime < CACHE_TTL:
        STATS["cached"] += 1
        return json.loads(cfile.read_text(encoding="utf-8"))
    if KEY:
        params["api_key"] = KEY
        qs = urllib.parse.urlencode(params, safe=":|!,*<>")
    url = f"{API}{path}?{qs}"
    for attempt in range(5):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 4:
                time.sleep(2 ** attempt)
                continue
            sys.exit(f"OpenAlex error {e.code} on {path}: {body}")
        except urllib.error.URLError as e:
            if attempt < 4:
                time.sleep(2 ** attempt)
                continue
            sys.exit(f"Network error on {path}: {e}")
    STATS["requests"] += 1
    STATS["cost_usd"] += float(data.get("meta", {}).get("cost_usd") or 0)
    if cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cfile.write_text(json.dumps(data), encoding="utf-8")
    return data


def tid(x: str) -> str:
    """Normalise 'https://openalex.org/T123' / 't123' / 'T123' -> 'T123'."""
    return x.rstrip("/").split("/")[-1].upper()


# ------------------------------------------------------------ catalogue -----
_CATALOG: dict[str, dict] | None = None


def catalog() -> dict[str, dict]:
    """All topics with subfield/field/domain (23 cheap calls, cached 30 days)."""
    global _CATALOG
    if _CATALOG is not None:
        return _CATALOG
    out: dict[str, dict] = {}
    page = 1
    while True:
        d = get("/topics", {"per-page": 200, "page": page,
                            "select": "id,display_name,subfield,field,domain"})
        for t in d["results"]:
            out[tid(t["id"])] = {
                "name": t["display_name"],
                "subfield": t["subfield"]["display_name"],
                "field": t["field"]["display_name"],
                "domain": t["domain"]["display_name"],
            }
        if len(d["results"]) < 200:
            break
        page += 1
    _CATALOG = out
    return out


def label(t: str) -> str:
    c = catalog().get(t)
    return f"{c['name']} [{c['field']}]" if c else t


def total_works() -> int:
    return get("/works", {"filter": "primary_topic.id:!null", "per-page": 1, "select": "id"})["meta"]["count"]


def total_authors() -> int:
    return get("/authors", {"filter": "topics.id:!null", "per-page": 1, "select": "id"})["meta"]["count"]


# --------------------------------------------------------------- counts -----
def neighbours(t: str) -> tuple[dict[str, int], int, bool]:
    """Co-occurring topics of t (any of a work's 3 topic slots).

    Returns (counts, n_any(t), complete). Without an API key only the top 200
    groups are available; then any topic not listed has count <= the smallest
    listed count (an upper bound), and complete=False.
    """
    counts: dict[str, int] = {}
    params = {"filter": f"topics.id:{t}", "group_by": "topics.id", "per-page": 200}
    if KEY:
        params["cursor"] = "*"
    while True:
        d = get("/works", params)
        for g in d["group_by"]:
            counts[tid(g["key"])] = g["count"]
        nxt = d["meta"].get("next_cursor")
        if not KEY or not nxt or not d["group_by"]:
            complete = bool(KEY) or len(d["group_by"]) < 200
            break
        params["cursor"] = nxt
    n = counts.get(t) or d["meta"]["count"]
    return counts, n, complete


def sizes(topics: list[str]) -> dict[str, int]:
    """Exact any-slot work counts, 50 topics per request via OR filter."""
    out: dict[str, int] = {}
    todo = list(dict.fromkeys(topics))
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        d = get("/works", {"filter": "topics.id:" + "|".join(chunk),
                           "group_by": "topics.id", "per-page": 200})
        got = {tid(g["key"]): g["count"] for g in d["group_by"]}
        for t in chunk:
            if t in got:
                out[t] = got[t]
    for t in todo:  # stragglers that fell outside the top-200 groups
        if t not in out:
            out[t] = count_works([t])
    return out


def count_works(ts: list[str]) -> int:
    f = ",".join(f"topics.id:{t}" for t in ts)
    return get("/works", {"filter": f, "per-page": 1, "select": "id"})["meta"]["count"]


def count_authors(ts: list[str]) -> int:
    f = ",".join(f"topics.id:{t}" for t in ts)
    return get("/authors", {"filter": f, "per-page": 1, "select": "id"})["meta"]["count"]


def sample_works(ts: list[str], k: int = 3) -> list[str]:
    f = ",".join(f"topics.id:{t}" for t in ts)
    d = get("/works", {"filter": f, "per-page": k, "sort": "cited_by_count:desc",
                       "select": "display_name,publication_year,cited_by_count"})
    return [f"{w.get('display_name') or '(untitled)'} ({w.get('publication_year')}, "
            f"{w.get('cited_by_count')} cites)" for w in d["results"]]


def lift(c: float, na: int, nb: int, N: int) -> float:
    return c * N / (na * nb) if na and nb else 0.0


def same(t1: str, t2: str, level: str) -> bool:
    if level == "none":
        return t1 == t2
    a, b = catalog().get(t1), catalog().get(t2)
    return bool(a and b and a[level] == b[level])


# -------------------------------------------------------------- commands ----
def cmd_resolve(args):
    d = get("/topics", {"search": args.text, "per-page": args.n,
                        "select": "id,display_name,works_count,subfield,field,keywords"})
    if not d["results"]:
        print("No topics matched. Try broader or field-specific wording.")
    for t in d["results"]:
        kw = ", ".join(k if isinstance(k, str) else str(k.get("display_name", k))
                       for k in (t.get("keywords") or [])[:6])
        print(f"{tid(t['id'])}  {t['display_name']}  [{t['subfield']['display_name']} / "
              f"{t['field']['display_name']}]  ~{t['works_count']:,} primary works\n        keywords: {kw}")


def person_test(a: str, c: str, NA: int) -> dict:
    au_a, au_c, au_ac = count_authors([a]), count_authors([c]), count_authors([a, c])
    return {"authors_A": au_a, "authors_C": au_c, "authors_both": au_ac,
            "author_lift": round(lift(au_ac, au_a, au_c, NA), 3)}


def cmd_pair(args):
    a, c = tid(args.a), tid(args.c)
    N, NA = total_works(), total_authors()
    nbA, nA, _ = neighbours(a)
    nbC, nC, _ = neighbours(c)
    obs = count_works([a, c])
    exp = nA * nC / N
    res = {"A": label(a), "C": label(c), "works_A": nA, "works_C": nC,
           "works_both": obs, "expected_if_independent": round(exp, 1),
           "lift_AC": round(obs / exp, 3) if exp else None}
    res.update(person_test(a, c, NA))
    bridges = sorted(set(nbA) & set(nbC) - {a, c})
    nb_sizes = sizes(bridges) if bridges else {}
    rows = []
    for b in bridges:
        la = lift(nbA[b], nA, nb_sizes[b], N)
        lc = lift(nbC[b], nC, nb_sizes[b], N)
        rows.append((min(la, lc), b, la, lc))
    rows.sort(reverse=True)
    res["bridges"] = [{"B": label(b), "lift_AB": round(la, 1), "lift_BC": round(lc, 1)}
                      for _, b, la, lc in rows[:args.k]]
    res["sample_works_both"] = sample_works([a, c]) if obs else []
    emit(res, args)


def cmd_open(args):
    seeds = [tid(s) for s in args.seeds]
    N, NA = total_works(), total_authors()
    cat = catalog()
    nbA_all, nA_all, floorA = {}, {}, {}
    for a in seeds:
        nb, n, complete = neighbours(a)
        nbA_all[a], nA_all[a] = nb, n
        floorA[a] = 0 if complete else min(nb.values())

    # ---- bridges B: strongly associated with any seed, split in/out of field
    a_sizes = sizes([b for a in seeds for b, cnt in nbA_all[a].items()
                     if b not in seeds and cnt >= args.min_count])
    cand_b = []
    for a in seeds:
        for b, cnt in nbA_all[a].items():
            if b in seeds or cnt < args.min_count or b not in a_sizes:
                continue
            cand_b.append((lift(cnt, nA_all[a], a_sizes[b], N), b, a))
    cand_b.sort(reverse=True)

    def spread(rows, k):  # at most 2 bridges per subfield, so one cluster can't dominate
        seen: dict[str, int] = {}
        out = []
        for row in rows:
            sf = cat.get(row[1], {}).get("subfield", row[1])
            if seen.get(sf, 0) < 2:
                out.append(row)
                seen[sf] = seen.get(sf, 0) + 1
            if len(out) == k:
                break
        return out

    inside = spread([x for x in cand_b if same(x[1], x[2], "field")], args.k_in)
    outside = spread([x for x in cand_b if not same(x[1], x[2], "field")], args.k_out)
    bridges = {}
    for l, b, a in inside + outside:
        if b not in bridges or l > bridges[b][0]:
            bridges[b] = (l, a)

    # ---- second hop: candidates C strongly linked to bridges
    nbB, nB = {}, {}
    for b in bridges:
        nbB[b], nB[b], _ = neighbours(b)
    pool = {c for b in bridges for c, cnt in nbB[b].items()
            if cnt >= args.min_count and c not in seeds and c not in bridges}
    pool = {c for c in pool if not any(same(c, a, args.exclude) for a in seeds)}
    c_sizes = sizes(sorted(pool))

    cands = []
    for c in pool:
        nC = c_sizes.get(c, 0)
        if nC < args.min_size:
            continue
        paths = []
        for b, (lab, a) in bridges.items():
            cnt = nbB[b].get(c)
            if not cnt:
                continue
            lbc = lift(cnt, nB[b], nC, N)
            if lbc >= args.min_bridge_lift:
                paths.append((min(lab, lbc), b, a, lab, lbc))
        if len(paths) < args.min_paths:
            continue
        # A-C co-occurrence (best case over seeds): exact or upper bound
        worst = []
        for a in seeds:
            if c in nbA_all[a]:
                obs, exact = nbA_all[a][c], True
            else:
                obs, exact = floorA[a], floorA[a] == 0
            worst.append((lift(obs, nA_all[a], nC, N), obs, exact, a))
        lac, obs, exact, a_best = max(worst)
        if exact and lac > args.max_lift_ac:
            continue  # already meets at/above chance: not a gap
        implied = max(p[0] for p in paths)
        score = math.log10(implied / max(lac, 1e-2)) * math.log2(1 + len(paths))
        cands.append({"C": c, "score": score, "paths": sorted(paths, reverse=True),
                      "lift_AC": lac, "obs_AC": obs, "exact": exact, "A": a_best,
                      "nC": nC, "implied": implied})
    cands.sort(key=lambda x: x["score"], reverse=True)

    # ---- verify the top of the pool: exact paper overlap + person test.
    # Final rank weights "nobody writes on both" and "nobody works on both"
    # equally (Sourati & Evans: alien = far from the people, not the facts).
    verified = []
    for x in cands[:args.top * args.verify_factor]:
        a, c = x["A"], x["C"]
        obs = x["obs_AC"] if x["exact"] else count_works([a, c])
        lac = lift(obs, nA_all[a], x["nC"], N)
        if lac > args.max_lift_ac:
            continue
        pt = person_test(a, c, NA)
        x.update(obs_AC=obs, lift_AC=lac, pt=pt)
        x["alien"] = math.log2(1 + len(x["paths"])) * (
            math.log10(x["implied"] / max(lac, 1e-2))
            + math.log10(1 / max(pt["author_lift"], 1e-2)))
        verified.append(x)
    verified.sort(key=lambda x: x["alien"], reverse=True)

    out = []
    for x in verified[:args.top]:
        a, c, obs, lac, pt = x["A"], x["C"], x["obs_AC"], x["lift_AC"], x["pt"]
        out.append({
            "C": label(c), "C_id": c, "C_subfield": cat.get(c, {}).get("subfield"),
            "alien_score": round(x["alien"], 2),
            "nearest_seed": label(a), "works_C": x["nC"],
            "works_both": obs, "lift_AC": round(lac, 3),
            "implied_lift_via_bridges": round(x["implied"], 1),
            "n_bridges": len(x["paths"]),
            "bridges": [f"{label(b)} (A-B {lab:.1f}x, B-C {lbc:.1f}x)"
                        for _, b, _, lab, lbc in x["paths"][:3]],
            **pt,
            "sample_works_both": sample_works([a, c], 2) if obs else [],
        })
    res = {"seeds": [label(s) for s in seeds],
           "mode": "full paging (API key)" if KEY else "top-200 neighbours, upper bounds (no key)",
           "bridges_used": [f"{label(b)} ({l:.1f}x)" for b, (l, _) in
                            sorted(bridges.items(), key=lambda kv: -kv[1][0])],
           "candidates_scanned": len(pool), "candidates_passing": len(cands),
           "candidates_verified": len(verified),
           "shortlist": out}
    emit(res, args)


# ---------------------------------------------------------------- output ----
def emit(res: dict, args):
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=2), encoding="utf-8")
    if "shortlist" in res:
        print(f"Seeds: {'; '.join(res['seeds'])}\nMode: {res['mode']}")
        print(f"Bridges: {'; '.join(res['bridges_used'])}")
        print(f"Scanned {res['candidates_scanned']} second-hop topics; "
              f"{res['candidates_passing']} passed filters; "
              f"{res['candidates_verified']} verified below chance.\n")
        for i, r in enumerate(res["shortlist"], 1):
            print(f"{i}. {r['C']}  ({r['C_subfield']})  [{r['C_id']}]  alien score {r['alien_score']}")
            print(f"   works together: {r['works_both']:,}  lift {r['lift_AC']}  "
                  f"vs bridge-implied {r['implied_lift_via_bridges']}x  "
                  f"via {r['n_bridges']} bridges")
            print(f"   authors spanning: {r['authors_both']:,}  (author lift {r['author_lift']})")
            for b in r["bridges"]:
                print(f"   - via {b}")
            for w in r["sample_works_both"]:
                print(f"   * existing: {w}")
    else:
        for k, v in res.items():
            if isinstance(v, list):
                print(f"{k}:")
                for item in v:
                    print(f"  - {item}")
            else:
                print(f"{k}: {v}")
    print(f"\n[{STATS['requests']} API calls, {STATS['cached']} cached, "
          f"~${STATS['cost_usd']:.4f}{'' if KEY else ' of the shared free $0.10/day'}]",
          file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--json", help="also write full results to this JSON file")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("resolve", help="find topic ids for a phrase")
    r.add_argument("text")
    r.add_argument("-n", type=int, default=5)
    r.set_defaults(fn=cmd_resolve)

    q = sub.add_parser("pair", help="examine one A-C pair")
    q.add_argument("a")
    q.add_argument("c")
    q.add_argument("-k", type=int, default=8, help="bridges to show")
    q.set_defaults(fn=cmd_pair)

    o = sub.add_parser("open", help="scan for alien partners of seed topic(s)")
    o.add_argument("seeds", nargs="+")
    o.add_argument("--top", type=int, default=12, help="shortlist size")
    o.add_argument("--k-in", type=int, default=5, help="bridges inside the seed's field")
    o.add_argument("--k-out", type=int, default=8, help="bridges outside the seed's field")
    o.add_argument("--exclude", choices=["none", "subfield", "field", "domain"], default="field",
                   help="drop candidates sharing this level with a seed (default: field)")
    o.add_argument("--min-count", type=int, default=50, help="min co-occurring works for a link")
    o.add_argument("--min-size", type=int, default=2000, help="min works for a candidate topic")
    o.add_argument("--min-bridge-lift", type=float, default=3.0)
    o.add_argument("--min-paths", type=int, default=2, help="min independent bridges")
    o.add_argument("--max-lift-ac", type=float, default=1.0,
                   help="drop pairs whose paper co-occurrence is above this x chance (default 1.0)")
    o.add_argument("--verify-factor", type=int, default=3,
                   help="verify top*factor candidates with exact counts (~3 calls each)")
    o.set_defaults(fn=cmd_open)

    args = p.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    args.fn(args)


if __name__ == "__main__":
    main()
