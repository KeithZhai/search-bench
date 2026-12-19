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


def hit(q, rows, k):
    doms = [d.lower() for d in q.get("domains", [])]
    strs = [s.lower() for s in q.get("strings", [])]
    for r in rows[:k]:
        u = (r.get("url") or "").lower()
        t = ((r.get("title") or "") + " " + (r.get("snippet") or "")).lower()
        if any(d in u for d in doms) or any(s in t for s in strs):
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
    a = ap.parse_args()
    qs = {q["id"]: q for q in map(json.loads, Path(a.queries).read_text(encoding="utf-8").splitlines()) if q}
    recs = [json.loads(l) for l in Path(a.results).read_text(encoding="utf-8").splitlines() if l.strip()]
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
    print("\nfailures")
    for r in recs:
        if not r["ok"]:
            print(f"  {r['provider']:10} {r['id']:7} {r['error'][:110]}")
    print("\nmisses at 10 (every provider)")
    for qid, q in qs.items():
        miss = [p for p in sorted(by) if not any(hit(q, r["results"], 10) for r in by[p] if r["id"] == qid)]
        if miss:
            print(f"  {qid:7} {q['cat']:13} missed by {len(miss)}/{len(by)}: {', '.join(miss)}")


if __name__ == "__main__":
    main()
