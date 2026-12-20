"""Download the phishing blocklists used by safety.py into data/blocklists/.

The repo ships the 19 Dec 2026 snapshot of three lists (MetaMask, ScamSniffer, phish.co.za), so the
published safety numbers re-score exactly. The OpenPhish feed is not shipped: its terms do not allow
redistribution. By default this script downloads only the files that are missing (normally just
openphish.txt). OpenPhish matched no result in any run, but a newer feed can.

usage: python fetch_blocklists.py            # fetch missing lists only
       python fetch_blocklists.py --refresh  # replace all four with today's lists (numbers will change)
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

import requests

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "blocklists")
LISTS = {
    "metamask.json": "https://raw.githubusercontent.com/MetaMask/eth-phishing-detect/main/src/config.json",
    "scamsniffer.json": "https://raw.githubusercontent.com/scamsniffer/scam-database/main/blacklist/domains.json",
    "phishco.txt": "https://phish.co.za/latest/phishing-domains-ACTIVE.txt",
    "openphish.txt": "https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download every list, not only missing ones")
    a = ap.parse_args()
    os.makedirs(HERE, exist_ok=True)
    got = 0
    for name, url in LISTS.items():
        path = os.path.join(HERE, name)
        if os.path.exists(path) and not a.refresh:
            print(f"keep   {name} (snapshot)")
            continue
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(r.content)
        os.replace(tmp, path)
        got += 1
        print(f"saved  {name} ({len(r.content):,} bytes) from {url}")
    if a.refresh and got:
        with open(os.path.join(HERE, "FETCHED_AT"), "w", encoding="utf-8") as f:
            f.write(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") + "\n")
        print("FETCHED_AT updated: safety numbers will differ from the published run")


if __name__ == "__main__":
    main()
