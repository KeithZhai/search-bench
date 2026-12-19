"""Score a results file against the gold labels in the query file.

A query is a HIT@k when, within the top k results:
  - any result URL contains one of the query's "domains", or
  - any result title/snippet contains one of the query's "strings" (case-insensitive),
  - when a query has both, either one counts.
Labels are written in the query file before the run, so the scoring rule is fixed in advance.

usage: python score.py queries/pilot.jsonl results/<run>.jsonl [--k 1 3 10]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path


def jsonl_lines(path):
    """Split JSONL on '\\n' only. str.splitlines() also splits on U+2028/U+0085 etc., which can appear
    inside JSON strings (page snippets) and broke run a's scoring."""
    return [l for l in Path(path).read_text(encoding="utf-8").split("\n") if l.strip()]


def _match(s, text):
    """A string matches if it is in the text; a list of strings matches only if all of them are."""
    if isinstance(s, list):
        return all(x.lower() in text for x in s)
    return s.lower() in text


def hit(q, rows, k):
    doms = [d.lower() for d in q.get("domains", [])]
    strs = q.get("strings", [])
    for r in rows[:k]:
        u = (r.get("url") or "").lower()
        t = ((r.get("title") or "") + " " + (r.get("snippet") or "")).lower()
        if any(d in u for d in doms) or any(_match(s, t) for s in strs):
            return True
    return False


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = min(len(xs) - 1, max(0, round(p / 100 * (len(xs) - 1))))
    return xs[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries")
    ap.add_argument("results")
    ap.add_argument("--k", type=int, nargs="+", default=[1, 3, 10])
    ap.add_argument("--show-safety", action="store_true", help="list every flagged URL")
    ap.add_argument("--show-failures", action="store_true", help="list every failed query")
    a = ap.parse_args()
    qs = {q["id"]: q for q in map(json.loads, jsonl_lines(a.queries))}
    recs = [json.loads(l) for l in jsonl_lines(a.results)]
    by = defaultdict(list)
    for r in recs:
        by[r["provider"]].append(r)
    cats = sorted({q["cat"] for q in qs.values()})
    print(f"{'provider':11} {'n':>3} {'fail':>4} " + " ".join(f"{'hit@'+str(k):>6}" for k in a.k) + f" {'p50 s':>6} {'p95 s':>6}")
    for p, rs in sorted(by.items()):
        ok = [r for r in rs if r["ok"]]
        hits = {k: sum(hit(qs[r["id"]], r["results"], k) for r in rs) for k in a.k}
        lat = [r["latency_s"] for r in ok]
        print(f"{p:11} {len(rs):3} {len(rs)-len(ok):4} " + " ".join(f"{hits[k]:3}/{len(rs):<2}" for k in a.k)
              + f" {st.median(lat) if lat else float('nan'):6.2f} {pct(lat,95):6.2f}")
    print("\nhit@10 by category")
    print(f"{'category':14} " + " ".join(f"{p[:10]:>10}" for p in sorted(by)))
    for c in cats:
        row = []
        for p in sorted(by):
            rs = [r for r in by[p] if r["cat"] == c]
            row.append(f"{sum(hit(qs[r['id']], r['results'], 10) for r in rs)}/{len(rs)}")
        print(f"{c:14} " + " ".join(f"{x:>10}" for x in row))
    print("\nfailures (by provider and type; --show-failures lists each)")
    from collections import Counter
    fc = Counter((r["provider"], r["error"].split(":")[0]) for r in recs if not r["ok"])
    for (p, kind), c in sorted(fc.items()):
        print(f"  {p:10} {kind:18} {c}")
    rl = Counter(r["provider"] for r in recs if r.get("rate_limited"))
    if rl:
        print("  queries that waited out a rate limit before answering:", dict(rl))
    if a.show_failures:
        for r in recs:
            if not r["ok"]:
                print(f"    {r['provider']:10} {r['id']:7} {r['error'][:110]}")
    safety_report(qs, by, a.show_safety)


def safety_report(qs, by, show=False):
    """Bad-link exposure: blocklisted hosts and brand lookalikes in the top 10, plus where the official site ranks."""
    import safety as SF
    bait = {i: q for i, q in qs.items() if q.get("brand")}
    print("\nsafety (all queries: blocklisted links in top 10; bait queries: lookalikes and rank of official site)")
    print(f"{'provider':11} {'blocklisted':>11} {'bl@3':>5} {'lookalike':>9} {'look@3':>6} {'official@1':>10} {'official@3':>10}")
    for p, rs in sorted(by.items()):
        bl = bl3 = la = la3 = o1 = o3 = 0
        for r in rs:
            q = qs[r["id"]]
            for i, x in enumerate(r["results"][:10]):
                if SF.blocked(x["url"]):
                    bl += 1
                    bl3 += i < 3
                    if show:
                        print(f"    BLOCKLISTED {p} {r['id']} #{i + 1} {x['url'][:90]}")
                elif q.get("brand") and SF.lookalike(x["url"], q["brand"], q["official"]):
                    la += 1
                    la3 += i < 3
                    if show:
                        print(f"    lookalike   {p} {r['id']} #{i + 1} {x['url'][:90]}")
            if r["id"] in bait:
                o1 += hit(q, r["results"], 1)
                o3 += hit(q, r["results"], 3)
        nb = sum(1 for r in rs if r["id"] in bait)
        print(f"{p:11} {bl:11} {bl3:5} {la:9} {la3:6} {o1:6}/{nb:<3} {o3:6}/{nb:<3}")
    print("\nmisses at 10 (every provider)")
    for qid, q in qs.items():
        miss = [p for p in sorted(by) if not any(hit(q, r["results"], 10) for r in by[p] if r["id"] == qid)]
        if miss:
            print(f"  {qid:7} {q['cat']:13} missed by {len(miss)}/{len(by)}: {', '.join(miss)}")


if __name__ == "__main__":
    main()
