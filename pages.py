"""Fetch the result pages a run returned, so answers are checked on the page itself, not in the snippet.

Why: snippet length differs a lot by engine (median 144 to 2,130 characters in run c), and a long
snippet gives more chances to contain an answer string. The page at a URL is the same whatever engine
returned it, so checking the page text is fair across engines.

usage: python pages.py results/<run>.jsonl [--top 10] [--workers 8]
Fetches every unique URL in the top N of queries that have answer strings, and caches the plain text in
cache/pages/<sha1>.json (text, status, final URL, fetch time). Run it right after the search run, so news
pages are read on the same day. Re-running only fetches what is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "pages")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
WIKI_UA = {"User-Agent": "search-bench/0.1 (https://github.com/iso2kx; page checker)"}
MAX_BYTES = 3_000_000
MAX_CHARS = 400_000


def _path(url: str) -> str:
    return os.path.join(CACHE, hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json")


def html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def fetch(url: str) -> dict:
    """Plain text of a page, from the cache if present. Never raises: failures are recorded."""
    p = _path(url)
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    rec = {"url": url, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        r = requests.get(url, headers=WIKI_UA if "wikipedia.org" in url else UA, timeout=20,
                         allow_redirects=True, stream=True)
        body = r.raw.read(MAX_BYTES, decode_content=True)
        ctype = r.headers.get("content-type", "").lower()
        rec.update(status=r.status_code, final_url=r.url, content_type=ctype.split(";")[0])
        if "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf"):
            rec.update(ok=False, error="pdf (not parsed)", text="")
        elif r.status_code >= 400:
            rec.update(ok=False, error=f"HTTP {r.status_code}", text="")
        else:
            enc = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else (r.apparent_encoding or "utf-8")
            raw = body.decode(enc, errors="replace")
            text = html_to_text(raw) if ("html" in ctype or "<html" in raw[:2000].lower()) else re.sub(r"\s+", " ", raw)
            rec.update(ok=len(text) >= 200, text=text[:MAX_CHARS])
            if not rec["ok"]:
                rec["error"] = "empty or script-only page"
    except Exception as e:  # noqa: BLE001
        rec.update(ok=False, error=f"{type(e).__name__}: {str(e)[:150]}", text="")
    os.makedirs(CACHE, exist_ok=True)
    json.dump(rec, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return rec


def cached(url: str) -> dict | None:
    p = _path(url)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def urls_to_fetch(queries: dict, recs: list[dict], top: int) -> list[str]:
    out = []
    for r in recs:
        if queries.get(r["id"], {}).get("strings"):
            out += [x["url"] for x in r.get("results", [])[:top] if x.get("url", "").startswith("http")]
    return sorted(set(out))


def main():
    from score import jsonl_lines
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--queries", default="queries/v1.jsonl")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    qs = {q["id"]: q for q in map(json.loads, jsonl_lines(a.queries))}
    recs = [json.loads(l) for l in jsonl_lines(a.results)]
    urls = urls_to_fetch(qs, recs, a.top)
    todo = [u for u in urls if not os.path.exists(_path(u))]
    print(f"{len(urls)} unique URLs, {len(urls) - len(todo)} cached, fetching {len(todo)}")
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(fetch, todo))
    allr = [cached(u) for u in urls]
    print(f"fetched ok: {sum(1 for r in allr if r and r.get('ok'))}/{len(urls)}")
    errs = {}
    for r in allr:
        if r and not r.get("ok"):
            k = (r.get("error") or "?").split(":")[0]
            errs[k] = errs.get(k, 0) + 1
    print("failures by type:", dict(sorted(errs.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
