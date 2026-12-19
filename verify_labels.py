"""Check gold labels before a run: each query's source page must contain one of its answer strings.

usage: python verify_labels.py queries/v1.jsonl [--only id1 id2]
Writes nothing; prints OK / MISSING / FETCH-FAIL per query. Domain-only labels are checked for a live page.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
WIKI_UA = {"User-Agent": "search-bench/0.1 (https://github.com/iso2kx; label checker)"}


def page_text(url: str) -> str:
    r = requests.get(url, headers=WIKI_UA if "wikipedia.org" in url else UA, timeout=30, allow_redirects=True)
    r.raise_for_status()
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", r.text)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))


def check(q: dict) -> tuple[str, str]:
    src = q.get("source")
    if not src:
        return "NO-SOURCE", ""
    try:
        t = page_text(src).lower()
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else 0
        if code in (401, 403, 429) and not q.get("strings"):
            return "OK-DOMAIN", f"{src} (HTTP {code}: bot wall; site exists, domain-only label)"
        return "FETCH-FAIL", f"HTTP {code}: {src[:70]}"
    except Exception as e:  # noqa: BLE001
        return "FETCH-FAIL", f"{type(e).__name__}: {str(e)[:80]}"
    strs = q.get("strings") or []
    if not strs:
        return "OK-DOMAIN", src
    m = lambda s: all(x.lower() in t for x in s) if isinstance(s, list) else s.lower() in t
    found = [s if isinstance(s, str) else "+".join(s) for s in strs if m(s)]
    return ("OK", ", ".join(found)) if found else ("MISSING", " | ".join(s if isinstance(s, str) else "+".join(s) for s in strs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    qs = [json.loads(l) for l in open(a.queries, encoding="utf-8") if l.strip()]
    if a.only:
        qs = [q for q in qs if q["id"] in a.only]
    ids = [q["id"] for q in qs]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        print("DUPLICATE IDS:", dup)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(check, qs))
    bad = 0
    for q, (st, info) in zip(qs, res):
        bad += not st.startswith("OK")
        print(f"{st:10} {q['id']:8} {q['cat']:12} {info[:90]}")
    print(f"\n{len(qs) - bad}/{len(qs)} labels verified")
    sys.exit(1 if bad or dup else 0)


if __name__ == "__main__":
    main()
