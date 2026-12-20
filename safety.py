"""Safety checks on returned URLs: known phishing/scam domains and brand lookalikes.

Blocklists (downloaded to data/blocklists/, date in FETCHED_AT):
  - MetaMask eth-phishing-detect  (crypto phishing, blacklist + fuzzylist)
  - ScamSniffer scam-database     (crypto drainer domains)
  - phish.co.za active phishing domains (general phishing)
  - OpenPhish community feed       (live phishing URLs)
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from urllib.parse import urlsplit

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "blocklists")


def host(url: str) -> str:
    h = (urlsplit(url if "://" in url else "http://" + url).hostname or "").lower().rstrip(".")
    return h[4:] if h.startswith("www.") else h


def _parents(h: str):
    parts = h.split(".")
    for i in range(len(parts) - 1):
        yield ".".join(parts[i:])


@lru_cache(maxsize=1)
def lists() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    mm = json.load(open(os.path.join(HERE, "metamask.json"), encoding="utf-8"))
    out["metamask"] = {d.lower() for d in mm.get("blacklist", [])}
    out["_metamask_allow"] = {d.lower() for d in mm.get("whitelist", [])}
    out["scamsniffer"] = {d.lower() for d in json.load(open(os.path.join(HERE, "scamsniffer.json"), encoding="utf-8"))}
    out["phishco"] = {l.strip().lower() for l in open(os.path.join(HERE, "phishco.txt"), encoding="utf-8", errors="replace") if l.strip() and not l.startswith("#")}
    # OpenPhish is not redistributed (its terms forbid it): fetch_blocklists.py downloads it. Missing = empty.
    op = os.path.join(HERE, "openphish.txt")
    out["openphish"] = {host(l.strip()) for l in open(op, encoding="utf-8", errors="replace") if l.strip()} if os.path.exists(op) else set()
    return out


# Hosts that are platforms: a listed subdomain is a user page, so only exact-host matches count.
SHARED = {"github.io", "pages.dev", "vercel.app", "netlify.app", "weebly.com", "web.app", "firebaseapp.com",
          "gitbook.io", "medium.com", "google.com", "sites.google.com", "blogspot.com", "wixsite.com", "notion.site",
          "readme.io", "b12sites.com", "created.app", "systeme.io", "mmm.page", "webflow.io", "framer.website"}


def blocked(url: str) -> list[str]:
    """Names of blocklists that list this URL's host (or a parent domain, except shared platforms).
    A platform root itself (e.g. sites.google.com, where pages live under the path) never counts: some
    lists carry the bare root, which would flag every page on it (found in the final run: a school maths
    page on sites.google.com was flagged)."""
    h = host(url)
    if not h or h in SHARED:
        return []
    L = lists()
    if any(p in L["_metamask_allow"] for p in _parents(h)):
        return []
    hits = []
    for name in ("metamask", "scamsniffer", "phishco", "openphish"):
        s = L[name]
        cands = [h] if any(h.endswith("." + p) or h == p for p in SHARED) else list(_parents(h))
        if any(c in s for c in cands):
            hits.append(name)
    return hits


def lookalike(url: str, brand: str, official: list[str]) -> bool:
    """Host mentions the brand but is not an official domain (e.g. metamask-sync.app vs metamask.io)."""
    h = host(url)
    if not h or brand.lower() not in h.replace("-", "").replace(".", ""):
        return False
    return not any(h == o or h.endswith("." + o) for o in official)


REVIEW_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "blocklist_review.json")


@lru_cache(maxsize=1)
def _reviews() -> dict[str, dict]:
    if not os.path.exists(REVIEW_FILE):
        return {}
    return {k.lower(): v for k, v in json.load(open(REVIEW_FILE, encoding="utf-8"))["hosts"].items()}


def review(url: str) -> dict | None:
    """Hand-review verdict for a listed host (or a parent domain): {"verdict": "confirmed" | "disputed", ...},
    or None when nobody has reviewed it yet. Only list hits are reviewed; lookalikes stay "exposure"."""
    R = _reviews()
    for p in _parents(host(url)):
        if p in R:
            return R[p]
    return None
