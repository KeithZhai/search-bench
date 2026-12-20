# Which search API should your agent use? 5 tested on 100 queries

As agents see wider adoption, search becomes a core part of them. It's the agent's gateway to up-to-date
data from outside its training. There are many free search APIs, but they don't all give good results.
Harnesses like Hermes Agent let you pick from a few options, so I wanted to know which one gives the most
accurate results, with the least noise and at a good speed.

This article is for tinkerers who want to own their agentic stack or harness developers integrating search APIs.

I tested five free tiers: Exa, Keenable, Parallel, Firecrawl, and Google through SearchApi. All five ran on
20 December 2026. The code and raw data are on GitHub: [iso2kx/search-bench](https://github.com/iso2kx/search-bench).

## Summary

- Exa, Keenable and Parallel are roughly equal. Each found a right page in its top 3 results for 95 to 97 of 100
  queries. With 100 queries, the gaps between them are too small to call a winner.
- Firecrawl and Google (through SearchApi) found one for 54 to 56. The gap between the two groups is real.
- On phishing-bait searches, Google returned the most fake wallet pages.

## How I tested

### The queries

The test set has 100 queries in nine types. Most are things an agent looks up every day. Some are
niche on purpose, like scam checks and phishing bait.

| type | queries | example (real query from the set) |
|---|---|---|
| fact | 14 | H-1B1 visa Singapore annual cap |
| fresh news | 12 | Seedly data breach |
| multi-hop | 7 | who is the CEO of the company that makes Claude Code |
| navigational | 8 | MAS investor alert list |
| non-English | 8 | ハイパーリキッド HIP-3 とは |
| phishing bait | 14 | ledger live download |
| scam check | 12 | USDT TRC20 contract address |
| Singapore local | 10 | how to report a scam Singapore |
| tech docs | 15 | error: externally-managed-environment pip install |

### The scoring

Each query has a right answer, checked by hand against a source page before the run. The answer is either:

- **an official domain.** For `MAS investor alert list`, the right domain is `mas.gov.sg`. Domains must match exactly,
  so a lookalike such as `evil-cpf.gov.sg.example` does not count as `cpf.gov.sg`.
- **a fact that must appear on the page.** For example, the number of H-1B1 visas Singapore gets a year.

A result is a **hit** if it is on the right domain, or if its page contains the fact. The main score is
**hit@3**: a hit anywhere in the top 3 results. I also report hit@1 and hit@10.

Scores check the page itself, not just the snippet (the short text each engine returns with a link).
Snippets range from about 140 characters (Firecrawl, Google) to about 2,000 (Parallel), so checking only
the snippet would favour engines with long ones.

### Keeping it fair

- I wrote the plan and the scoring rules before the final run. Every change after that is dated and
  listed in `PREREGISTRATION.md` (13 changes).
- I compared engines query by query and corrected for running many comparisons (exact McNemar test, Holm
  correction).

## Accuracy and speed

| engine | hit@1 | hit@3 | likely hit@3 range (95%) | hit@10 | median time | slowest 1 in 20 |
|---|---|---|---|---|---|---|
| Exa | 85 | 97 | 92 to 99% | 98 | 0.77 s | 1.94 s |
| Keenable | 88 | 95 | 89 to 98% | 96 | 0.70 s | 2.07 s |
| Parallel | 78 | 95 | 89 to 98% | 99 | 0.99 s | 1.88 s |
| Firecrawl | 43 | 56 | 46 to 65% | 69 | 1.00 s | 2.47 s |
| SearchApi (Google) | 40 | 54 | 45 to 64% | 69 | 2.57 s | 7.39 s |

Exa, Keenable and Parallel found a right page in the top 3 for 95 to 97 queries. Firecrawl and Google
found one for 54 to 56.

Query by query, Exa beat Keenable on 3 queries and lost on 1. Exa and
Parallel split 3 to 2, and Keenable and Parallel split 3 to 4. None of these gaps is significant. Each of
the three is clearly ahead of Firecrawl and Google (p < 0.001). Firecrawl and Google are level, 19
queries to 17.

Keenable put a right page at #1 for 88 queries, Exa for 85 and Parallel for 78. If your agent reads only
the top result, that matters. That gap isn't statistically clear either.

**Some query types show bigger gaps** (hit@3):

| type | Exa | Keenable | Parallel | Firecrawl | SearchApi |
|---|---|---|---|---|---|
| tech docs (15) | 15 | 15 | 15 | 9 | 6 |
| navigational (8) | 8 | 8 | 7 | 1 | 3 of 7 |
| Singapore local (10) | 10 | 9 | 10 | 3 | 4 |
| scam check (12) | 11 | 11 | 11 | 5 | 6 |
| phishing bait (14) | 12 | 12 | 12 | 10 | 5 |

Each type has only 7 to 15 queries, so treat these as rough patterns.

**Speed won't decide it.** The other four engines answer in about one second. Google through SearchApi
takes 2.57 seconds, and 7.39 seconds for the slowest 1 in 20 calls. It scrapes a live Google page, so
that is expected.

Checking only snippets gives the same two groups, but drops Firecrawl and Google by 8 to 9 points.

## Safety

### Blocklists

I checked every top-10 result against four phishing blocklists: MetaMask's eth-phishing-detect,
ScamSniffer, phish.co.za and OpenPhish. Then I reviewed every listed site by hand.

| engine | listed links (top 10) | confirmed fakes | official site in top 3 (14 bait queries) |
|---|---|---|---|
| Exa | 3 | 2 | 12 |
| Keenable | 2 | 1 | 12 |
| Parallel | 3 | 2 | 12 |
| Firecrawl | 6 | 2 | 10 |
| SearchApi (Google) | 3 | 3 | 5 |

By the blocklists alone, every engine looks fairly safe.

However, they flag real sites like `apkpure.com` and `sites.google.com`. The scam lists also miss many fakes.
I accounted for these issues by verifying the domain.

### Fake pages the blocklists miss

For `ledger live download`, every other engine put a real ledger.com page first. Google's first nine
links were all lookalike sites, and none was on ledger.com. The top four:

1. `eng-liveledger.created.app`
2. `download-engledge.created.app`
3. `ledgerlive-ledgers.us`
4. `engapp-ledglive.systeme.io`

Google's AI Overview above the links did cite Ledger's own site. An agent that reads only the links
would not see it.

Many of these fakes are on free site builders like created.app and systeme.io. I hadn't planned to count
them, so this part is exploratory. I counted site-builder pages whose name imitates the brand, in the
top 10 of the 14 bait queries:

| engine | impersonation pages (top 10) | in top 3 |
|---|---|---|
| SearchApi (Google) | 19 | 6 |
| Firecrawl | 6 | 1 |
| Parallel | 1 | 0 |
| Exa | 0 | 0 |
| Keenable | 0 | 0 |

17 of Google's 19 impersonation pages are not on any blocklist. All five engines together returned 22
different pages like this. When I opened them, 11 still had a title claiming to be the real wallet or app. The rest were gone or showed no
content.

## Why Google scored low here

SearchApi did its job. All 630 Google redirect links resolved to their real
destination. Every request went to google.com with Singapore and English settings, and the links match
what Google showed.

The low score comes from how Google ranks short, agent-style queries:

- For `MAS investor alert list`, results 1, 2, 5 and 8 were Facebook posts, and mas.gov.sg was not in the
  top nine.
- For `Dune analytics API docs`, Google returned pages of Dune queries. The API docs weren't in its results.

Google also returns more than links. 98 of 99 responses had an AI Overview, and 67 had a "People also
ask" box. I scored only the normal list of links, for every engine. An agent that reads the AI Overview
may do better than this table shows.

So this result measures Google's normal links, delivered through SearchApi. It does not measure how well
SearchApi scrapes.

## What went wrong

- **Slow link resolving.** SearchApi's free Resolve API often answered "not ready", so in the final run
  each query took minutes. I stopped it between queries without losing a result. Then I ran all the
  searches first and resolved the links afterwards from the saved responses.
- **Run-to-run noise.** In the pilot runs, between 2 and 13 queries changed their #1 result between two
  runs of the same engine. One run is a snapshot.

## Pricing

| engine | per 1,000 searches | free allowance |
|---|---|---|
| Exa | $4 (lite) to $7 (auto) | $10 credit a month |
| Keenable | $4 | 100K requests a month |
| Parallel | from $1 | $5 a month, plus up to $80 at signup |
| Firecrawl | about $7.60 (Hobby) to $1.98 (Standard) | 1,000 credits a month (500 searches) |
| SearchApi | $4 (Developer) down to $1 (5M plan) | 100 searches |

List prices checked on 20 December 2026. I tested Exa, Keenable and Parallel through their free
endpoints that need no API key. Their paid APIs can rank differently.

## Limits

- One run on one day. Rankings change between runs.
- Pages were fetched once. A later re-fetch can move the scores slightly.
- Only the normal links were scored. Google's AI Overview and answer boxes were not.

## Reproduce it

```
python run.py queries/v1.jsonl exa keenable parallel firecrawl --tag final --rl-pause 120 --max-wait 7200
SEARCHAPI_DEFER_RESOLVE=1 python run.py queries/v1-searchapi.jsonl searchapi --tag final
python searchapi_resolve.py results/<searchapi run>.jsonl
python fetch_blocklists.py
python pages.py results/<run>.jsonl
python score.py queries/v1.jsonl results/combined/v1-final.jsonl --mode page --stats --show-safety
```

You don't need API keys to re-score. Every raw response is in `results/`, and all raw Google responses are
in `cache/searchapi/`. The plan, and every change I made to it, is in
[`PREREGISTRATION.md`](https://github.com/iso2kx/search-bench/blob/main/PREREGISTRATION.md).
