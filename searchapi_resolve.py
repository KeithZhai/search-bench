"""Resolve Google redirect links in the SearchApi cache, then rebuild a SearchApi results file from it.

Why: the free Resolve API often answers "not ready", and waiting inside the search run made each query
take minutes, so SearchApi fell hours behind the other engines. The run uses SEARCHAPI_DEFER_RESOLVE=1
(search only, cached at once); this script resolves afterwards. It spends no search credits: it only
reads the cache and calls the free google_resolve engine.

usage: python searchapi_resolve.py results/<searchapi run>.jsonl [--rounds 12]
Writes results/<same name> with resolved URLs (original file kept as <name>.unresolved.jsonl).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import time

import providers as P
from score import jsonl_lines


def pending(data: dict) -> list[dict]:
    return [r for r in data.get("organic_results") or [] if r.get("link_token")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--rounds", type=int, default=12)
    a = ap.parse_args()
    key = os.environ.get("SEARCHAPI_API_KEY") or os.environ.get("SEARCHAPI_KEY")
    if not key:
        raise SystemExit("SEARCHAPI_API_KEY not set")
    files = sorted(glob.glob(os.path.join(P.CACHE_DIR, "*.json")))
    docs = {f: json.load(open(f, encoding="utf-8")) for f in files}
    start = sum(len(pending(d)) for d in docs.values())
    n_err = lambda: sum(1 for d in docs.values() for r in d.get("organic_results") or [] if r.get("resolve_error"))
    err0 = n_err()
    print(f"{len(files)} cached searches, {start} redirect links to resolve")
    for rnd in range(a.rounds):
        todo = [(f, r) for f, d in docs.items() for r in pending(d)]
        if not todo:
            break
        before = len(todo)
        for i in range(0, len(todo), 25):
            batch = todo[i:i + 25]
            body = {"engine": "google_resolve", "results": [{"link_token": r["link_token"], "i": n} for n, (_, r) in enumerate(batch)]}
            try:
                resp = P.requests.post("https://www.searchapi.io/api/v1/search", json=body, timeout=120,
                                       headers={**P.UA, "Authorization": f"Bearer {key}"})
            except Exception as e:  # noqa: BLE001
                print(f"  round {rnd + 1}: request failed ({type(e).__name__}); will retry")
                continue
            if resp.status_code >= 400:
                print(f"  round {rnd + 1}: HTTP {resp.status_code} {resp.text[:120]}")
                continue
            for row in resp.json().get("results") or []:
                n = row.get("i")
                if not isinstance(n, int) or n >= len(batch):
                    continue
                f, r = batch[n]
                if not row.get("link_token"):
                    r["link"], r["resolved"] = row.get("link", r.get("link")), True
                    r.pop("link_token", None)
                elif row.get("error"):
                    r["resolve_error"] = row["error"]
                    r.pop("link_token", None)
        for f, d in docs.items():
            P._save_json(f, d)
        left = sum(len(pending(d)) for d in docs.values())
        print(f"  round {rnd + 1}: {before - left} resolved or closed, {left} still pending")
        if left == before and rnd >= 2:
            break
        time.sleep(5)
    left = sum(len(pending(d)) for d in docs.values())
    errors = n_err() - err0  # this run only; earlier runs' errors are already closed
    print(f"done: {start - left - errors} resolved, {errors} will not resolve, {left} still pending")

    # rebuild the run file from the cache: same records, URLs from the (now resolved) cache
    src = a.results
    keep = src.replace(".jsonl", ".unresolved.jsonl")
    if not os.path.exists(keep):
        shutil.copyfile(src, keep)
    os.environ["SEARCHAPI_DEFER_RESOLVE"] = "1"  # read the cache only; no network
    out = []
    for rec in map(json.loads, jsonl_lines(keep)):
        if rec["ok"]:
            rows = P.searchapi(rec["q"], 10)
            rec["results"], rec["n"] = rows, len(rows)
            rec["unresolved_links"] = sum(1 for x in rows if "google.com/" in x["url"])
        out.append(rec)
    open(src, "w", encoding="utf-8").write("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n")
    print(f"rebuilt {src}: {len(out)} records, unresolved Google redirect links left: {sum(r.get('unresolved_links', 0) for r in out)}")


if __name__ == "__main__":
    main()
