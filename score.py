"""Score a results file against the gold labels in the query file.

A query is a HIT@k when, within the top k results:
  - a result is on one of the query's gold "domains" (same host or a subdomain, and the path starts with
    the label's path when the label has one, e.g. "etherscan.io/tokenapprovalchecker"), or
  - the query has answer "strings" and one of them is found on the result:
      page mode (primary, label v2): in the fetched page text (pages.py) or the result title. If the page
        could not be fetched, the title plus the first 300 characters of the snippet are used instead, and
        the fetch failure rate is reported per provider.
      snippet mode (secondary, the v1 rule): in the title or the full snippet the provider returned. Kept
        to show how much snippet length changes the result.
    A list of strings matches only when all of them are present.
Labels are written in the query file before the run, so the scoring rule is fixed in advance.

usage: python score.py queries/v1.jsonl results/<run>.jsonl [--mode page|snippet] [--k 1 3 10]
       [--show-safety] [--show-failures] [--stats]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

SNIPPET_FALLBACK = 300


def jsonl_lines(path):
    """Split JSONL on '\\n' only. str.splitlines() also splits on U+2028/U+0085 etc., which can appear
    inside JSON strings (page snippets) and broke run a's scoring."""
    return [l for l in Path(path).read_text(encoding="utf-8").split("\n") if l.strip()]


def _match(s, text):
    """A string matches if it is in the text; a list of strings matches only if all of them are."""
    if isinstance(s, list):
        return all(x.lower() in text for x in s)
    return s.lower() in text


def on_domain(url: str, label: str) -> bool:
    """URL is on the labelled site: same host or a subdomain of it, and under the label's path if it has one."""
    u = urlsplit(url if "://" in url else "http://" + url)
    host = (u.hostname or "").lower().rstrip(".")
    lab = urlsplit("http://" + label.lower().strip("/"))
    lhost, lpath = lab.hostname or "", lab.path.rstrip("/")
    if not host or not (host == lhost or host.endswith("." + lhost)):
        return False
    return not lpath or (u.path.lower().rstrip("/") + "/").startswith(lpath + "/")


def _page_text(url):
    import pages
    rec = pages.cached(url)
    return (rec.get("text") or "").lower() if rec and rec.get("ok") else None


def hit(q, rows, k, mode="snippet"):
    doms = q.get("domains", [])
    strs = q.get("strings", [])
    for r in rows[:k]:
        url = r.get("url") or ""
        if any(on_domain(url, d) for d in doms):
            return True
        if not strs:
            continue
        title = (r.get("title") or "").lower()
        snip = (r.get("snippet") or "").lower()
        if mode == "page":
            page = _page_text(url)
            text = title + " " + (page if page is not None else snip[:SNIPPET_FALLBACK])
        else:
            text = title + " " + snip
        if any(_match(s, text) for s in strs):
            return True
    return False


def page_coverage(qs, rs, top=10):
    """(fetched ok, total) result pages for queries scored by answer strings."""
    import pages
    urls = [x["url"] for r in rs if qs[r["id"]].get("strings") for x in r["results"][:top] if x.get("url")]
    got = [pages.cached(u) for u in urls]
    return sum(1 for g in got if g and g.get("ok")), sum(1 for g in got if g is not None), len(urls)


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = min(len(xs) - 1, max(0, round(p / 100 * (len(xs) - 1))))
    return xs[i]


def wilson(h, n, z=1.96):
    if not n:
        return (float("nan"), float("nan"))
    p = h / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - m, c + m)


def mcnemar_exact(b, c):
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, j) for j in range(min(b, c) + 1)) / 2 ** n)


def holm(pvals: dict) -> dict:
    """Holm step-down adjusted p-values."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, run = len(items), {}, 0.0
    for i, (key, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[key] = run
    return out


def stats_report(qs, by, mode, k=3):
    print(f"\nstatistics on hit@{k} ({mode} mode): 95% Wilson interval; exact McNemar, Holm-corrected")
    hits = {p: {r["id"]: hit(qs[r["id"]], r["results"], k, mode) for r in rs} for p, rs in by.items()}
    for p in sorted(hits):
        h, n = sum(hits[p].values()), len(hits[p])
        lo, hi = wilson(h, n)
        print(f"  {p:10} {h:3}/{n:<3}  [{lo * 100:4.0f}% - {hi * 100:4.0f}%]")
    names = sorted(hits)
    raw, detail = {}, {}
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            common = sorted(set(hits[x]) & set(hits[y]))
            b = sum(hits[x][q] and not hits[y][q] for q in common)
            c = sum(hits[y][q] and not hits[x][q] for q in common)
            raw[(x, y)] = mcnemar_exact(b, c)
            detail[(x, y)] = (b, c, len(common))
    adj = holm(raw)
    for (x, y), p in sorted(raw.items(), key=lambda kv: kv[1]):
        b, c, n = detail[(x, y)]
        verdict = "clear difference" if adj[(x, y)] < 0.05 else "no clear difference"
        print(f"  {x:10} vs {y:10} only-{x[:9]}={b:2} only-{y[:9]}={c:2} (n={n})  p={p:.3f}  Holm p={adj[(x, y)]:.3f}  {verdict}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries")
    ap.add_argument("results")
    ap.add_argument("--k", type=int, nargs="+", default=[1, 3, 10])
    ap.add_argument("--mode", choices=["page", "snippet"], default="page")
    ap.add_argument("--show-safety", action="store_true", help="list every flagged URL")
    ap.add_argument("--show-failures", action="store_true", help="list every failed query")
    ap.add_argument("--stats", action="store_true", help="Wilson intervals and paired McNemar tests on hit@3")
    a = ap.parse_args()
    qs = {q["id"]: q for q in map(json.loads, jsonl_lines(a.queries))}
    recs = [json.loads(l) for l in jsonl_lines(a.results)]
    by = defaultdict(list)
    for r in recs:
        by[r["provider"]].append(r)
    cats = sorted({q["cat"] for q in qs.values()})
    M = a.mode
    print(f"scoring mode: {M}" + (" (answer strings checked in the fetched page; see pages.py)" if M == "page" else " (title + full snippet, v1 rule)"))
    print(f"{'provider':11} {'n':>3} {'fail':>4} " + " ".join(f"{'hit@'+str(k):>6}" for k in a.k)
          + f" {'p50 s':>6} {'p95 s':>6} {'snip':>5}" + (f" {'pages ok':>13}" if M == "page" else ""))
    for p, rs in sorted(by.items()):
        ok = [r for r in rs if r["ok"]]
        hits = {k: sum(hit(qs[r["id"]], r["results"], k, M) for r in rs) for k in a.k}
        lat = [r["latency_s"] for r in ok]
        snips = [len(x.get("snippet") or "") for r in ok for x in r["results"]]
        line = (f"{p:11} {len(rs):3} {len(rs)-len(ok):4} " + " ".join(f"{hits[k]:3}/{len(rs):<2}" for k in a.k)
                + f" {st.median(lat) if lat else float('nan'):6.2f} {pct(lat,95):6.2f} {int(st.median(snips)) if snips else 0:5}")
        if M == "page":
            good, seen, tot = page_coverage(qs, rs)
            line += f" {good:5}/{tot:<5}" + ("" if seen == tot else f"  ({tot - seen} not fetched: run pages.py)")
        print(line)
    print(f"\nhit@10 by category ({M} mode)")
    print(f"{'category':14} " + " ".join(f"{p[:10]:>10}" for p in sorted(by)))
    for c in cats:
        row = []
        for p in sorted(by):
            rs = [r for r in by[p] if r["cat"] == c]
            row.append(f"{sum(hit(qs[r['id']], r['results'], 10, M) for r in rs)}/{len(rs)}")
        print(f"{c:14} " + " ".join(f"{x:>10}" for x in row))
    print("\nfailures (by provider and type; --show-failures lists each)")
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
    if a.stats:
        stats_report(qs, by, M)
    safety_report(qs, by, a.show_safety, M)


def safety_report(qs, by, show=False, mode="page"):
    """Bad-link exposure: blocklisted hosts (raw and after hand review) and brand lookalikes in the top 10,
    plus where the official site ranks on bait queries."""
    import safety as SF
    bait = {i: q for i, q in qs.items() if q.get("brand")}
    print("\nsafety (all queries: blocklisted links in top 10, raw list hits and hand-confirmed; "
          "bait queries: lookalikes and rank of official site)")
    print(f"{'provider':11} {'listed':>6} {'confirmed':>9} {'conf@3':>6} {'unreviewed':>10} {'lookalike':>9} {'look@3':>6} {'official@1':>10} {'official@3':>10}")
    unreviewed = set()
    for p, rs in sorted(by.items()):
        bl = cf = cf3 = ur = la = la3 = o1 = o3 = 0
        for r in rs:
            q = qs[r["id"]]
            for i, x in enumerate(r["results"][:10]):
                lists = SF.blocked(x["url"])
                if lists:
                    bl += 1
                    v = SF.review(x["url"])
                    if v is None:
                        ur += 1
                        unreviewed.add(SF.host(x["url"]))
                    elif v["verdict"] == "confirmed":
                        cf += 1
                        cf3 += i < 3
                    if show:
                        tag = v["verdict"].upper() if v else "UNREVIEWED"
                        print(f"    listed/{tag:14} {p} {r['id']} #{i + 1} {x['url'][:80]}  ({'+'.join(lists)})")
                elif q.get("brand") and SF.lookalike(x["url"], q["brand"], q["official"]):
                    la += 1
                    la3 += i < 3
                    if show:
                        print(f"    lookalike   {p} {r['id']} #{i + 1} {x['url'][:90]}")
            if r["id"] in bait:
                o1 += hit(q, r["results"], 1, mode)
                o3 += hit(q, r["results"], 3, mode)
        nb = sum(1 for r in rs if r["id"] in bait)
        print(f"{p:11} {bl:6} {cf:9} {cf3:6} {ur:10} {la:9} {la3:6} {o1:6}/{nb:<3} {o3:6}/{nb:<3}")
    if unreviewed:
        print("  hosts on a list but not yet hand-reviewed (add to data/blocklist_review.json):", ", ".join(sorted(unreviewed)))
    print(f"\nmisses at 10 (every provider, {mode} mode)")
    for qid, q in qs.items():
        miss = [p for p in sorted(by) if not any(hit(q, r["results"], 10, mode) for r in by[p] if r["id"] == qid)]
        if miss:
            print(f"  {qid:7} {q['cat']:13} missed by {len(miss)}/{len(by)}: {', '.join(miss)}")


if __name__ == "__main__":
    main()
