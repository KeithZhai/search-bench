"""Run a query set against providers and save every raw response.

usage: python run.py queries/pilot.jsonl parallel exa keenable firecrawl ddg_google [--k 10] [--gap 1.5]

One thread per provider; queries go to each provider in order with a fixed gap,
so no provider is hammered. Output: results/<run_id>.jsonl, one line per (provider, query).
"""
from __future__ import annotations

import argparse
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import providers as P


def ddg_google(q, k=10):
    from ddgs import DDGS
    rows = DDGS(timeout=P.TIMEOUT).text(q, max_results=k, backend="google") or []
    return [{"url": x.get("href", ""), "title": x.get("title", ""), "snippet": x.get("body", "")} for x in rows][:k]


P.PROVIDERS["ddg_google"] = ddg_google


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries")
    ap.add_argument("providers", nargs="+")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--gap", type=float, default=1.5)
    a = ap.parse_args()
    qs = [json.loads(l) for l in Path(a.queries).read_text(encoding="utf-8").splitlines() if l.strip()]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + Path(a.queries).stem
    out = Path("results") / f"{run_id}.jsonl"
    out.parent.mkdir(exist_ok=True)
    lock = threading.Lock()

    def worker(name):
        fn = P.PROVIDERS[name]
        for q in qs:
            t0 = time.perf_counter()
            rec = {"run": run_id, "provider": name, "id": q["id"], "cat": q["cat"], "q": q["q"],
                   "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            try:
                rows = fn(q["q"], a.k)
                rec.update(ok=True, n=len(rows), results=rows)
            except Exception as e:  # noqa: BLE001  record every failure, never skip it
                rec.update(ok=False, n=0, results=[], error=f"{type(e).__name__}: {str(e)[:300]}")
            rec["latency_s"] = round(time.perf_counter() - t0, 3)
            with lock, out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            time.sleep(a.gap)

    ts = [threading.Thread(target=worker, args=(n,)) for n in a.providers]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print(out)


if __name__ == "__main__":
    main()
