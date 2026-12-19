"""Run a query set against providers and save every raw response.

usage: python run.py queries/v1.jsonl exa keenable [--gap 1.5] [--limit N] [--tag a]

One thread per provider, same seeded order for all, fixed gap between calls. Rate-limit refusals are
waited out (--rl-pause, up to --max-wait) instead of scored as misses. Paid providers (providers.PAID)
get no warm-up and no retry. Output: results/<run_id>.jsonl, one line per (provider, query).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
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
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-warmup", dest="warmup", action="store_false")
    ap.add_argument("--no-retry", dest="retry", action="store_false")
    ap.add_argument("--tag", default="", help="suffix for the run id, e.g. a or b for repeat runs")
    ap.add_argument("--limit", type=int, default=0, help="only the first N queries of the shuffled order (smoke tests)")
    ap.add_argument("--rl-pause", type=float, default=60, help="seconds to wait after a rate-limit refusal")
    ap.add_argument("--max-wait", type=float, default=3600, help="total rate-limit waiting allowed per provider")
    a = ap.parse_args()
    bad = [p for p in a.providers if p not in P.PROVIDERS]
    if bad:
        ap.error(f"unknown provider(s): {bad}")
    qs = [json.loads(l) for l in Path(a.queries).read_text(encoding="utf-8").split("\n") if l.strip()]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + Path(a.queries).stem + (f"-{a.tag}" if a.tag else "")
    out = Path("results") / f"{run_id}.jsonl"
    out.parent.mkdir(exist_ok=True)
    lock = threading.Lock()

    def worker(name):
        fn = P.PROVIDERS[name]
        paid = name in P.PAID
        if a.warmup and not paid:  # unscored first call: connection setup, TLS, any cold start
            try:
                fn("warm up", 1)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(a.gap)
        order = list(qs)
        random.Random(a.seed).shuffle(order)
        if a.limit:
            order = order[: a.limit]
        waited = 0.0
        for q in order:
            rec = {"run": run_id, "provider": name, "id": q["id"], "cat": q["cat"], "q": q["q"],
                   "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "retries": 0, "rate_limited": 0}
            attempt = 0
            while True:
                t0 = time.perf_counter()
                try:
                    rows = fn(q["q"], a.k)
                    rec.update(ok=True, n=len(rows), results=rows)
                    rec.pop("error", None)
                except P.RateLimited as e:
                    rec.update(ok=False, n=0, results=[], error=f"RateLimited: {str(e)[:300]}")
                except Exception as e:  # noqa: BLE001  record every failure, never skip it
                    rec.update(ok=False, n=0, results=[], error=f"{type(e).__name__}: {str(e)[:300]}")
                rec["latency_s"] = round(time.perf_counter() - t0, 3)
                meta = P.last_meta() if paid else {}
                if meta.get("latency_s") is not None:
                    rec["latency_s"], rec["cached"] = meta["latency_s"], meta.get("cached", False)
                if rec["ok"]:
                    break
                if rec["error"].startswith("RateLimited") and not paid and waited < a.max_wait:
                    # the provider refused us: wait and ask again, so a quota cut-off is not scored as a miss
                    pause = min(a.rl_pause, a.max_wait - waited)
                    rec["rate_limited"] += 1
                    waited += pause
                    time.sleep(pause)
                    continue
                if attempt or not a.retry or paid:
                    break
                attempt = 1
                rec["retries"] = 1
                time.sleep(10)
            with lock, out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if not rec["ok"] and rec["error"].startswith("RateLimited") and not paid:
                print(f"{name}: still rate limited after {waited:.0f}s of waiting; stopping this provider", file=sys.stderr)
                return
            time.sleep(a.gap)

    ts = [threading.Thread(target=worker, args=(n,)) for n in a.providers]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print(out)


if __name__ == "__main__":
    main()
