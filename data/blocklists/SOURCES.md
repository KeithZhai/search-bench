# Blocklist sources

Snapshot downloaded on 19 Dec 2026 (UTC, see `FETCHED_AT`). Each list keeps its own licence.

| file | source | licence |
|---|---|---|
| `metamask.json` | https://github.com/MetaMask/eth-phishing-detect (`src/config.json`) | DBAD 1.2, see `LICENSES/` |
| `scamsniffer.json` | https://github.com/scamsniffer/scam-database (`blacklist/domains.json`) | GPL-3.0, see `LICENSES/` |
| `phishco.txt` | https://phish.co.za/latest/phishing-domains-ACTIVE.txt (Phishing.Database project) | MIT, see `LICENSES/` |
| `openphish.txt` | https://github.com/openphish/public_feed | not included: OpenPhish terms do not allow redistribution. Run `python fetch_blocklists.py`. |

OpenPhish matched no result in any run of this benchmark, so leaving it out does not change the published numbers.
