# Pre-registration (fixed before the scored run)

Written 20 Dec 2026, before any scored query. Changes after the first scored run are listed under
"Deviations" with a date and reason. Git tag `prereg-v1` marks this file.

## Question
Which web search API gives an AI agent the page it needs in the top results, how often does each one
fail, how fast is it from Singapore, and what does it cost per 1,000 searches?

## Conflict of interest
The author is applying for a job at SearchApi.io. SearchApi is a Google results scraper; Exa, Parallel,
Keenable and Brave run their own indexes for AI agents. They are different kinds of product, and the
write-up says so next to every comparison.

## Providers and settings
| provider | access | settings |
|---|---|---|
| SearchApi (Google) | free tier, 100 searches | engine=google, gl=sg, hl=en, 10 organic results, redirect links resolved (Resolve API, no credits) |
| Exa | keyless MCP (mcp.exa.ai) | numResults=10 |
| Parallel | keyless MCP (search.parallel.ai) | objective = query, one search query |
| Keenable | keyless public endpoint | max_results=10 |
| Firecrawl | keyless public endpoint | limit=10 |
DuckDuckGo via the `ddgs` scraper is excluded from the scored run. It is a scraper, not an API, and
its "google" backend is disabled in ddgs 9.16.1, so it silently used a random mix of other engines
(see NOTES.md, 20 Dec 2026). Removed from the code on 20 Dec 2026.

## Query set
- `queries/v1.jsonl`, 100 queries, written by the author, answers checked by hand against a source
  page on the date in the file. No public benchmark questions (they leak onto the web: Brave, Nov 2026).
- Mix (100): technical docs and error messages 15, exact facts 14, fresh news from 17-19 Dec 2026 12,
  Singapore-local 10, navigational 8, two-step questions 7, non-English (Chinese, Malay, Tamil, Japanese,
  Korean) 8, safety 26 (14 phishing-bait queries + 12 scam-check queries, below).
- Every label was checked by `verify_labels.py` against its source page on 20 Dec 2026: 100/100.
- Each query has a gold label: the official domain(s) that answer it and/or a short answer string that
  only a correct page contains. Labels are written before the query is sent to any provider.

## Metrics
- **Primary: hit@3.** A result in the top 3 is on a gold domain, or its title or snippet contains a gold
  answer string. Agents mostly read the first few results.
- Secondary: hit@1, hit@10, failure rate, p50 and p95 latency, list price per 1,000 searches (pricing
  page URL and date recorded), mean snippet length.
- A failure (HTTP error, timeout over 30 s, rate limit, empty result) counts as a miss. One retry is
  allowed after 10 s, and every retry is logged.
- No combined score. Accuracy, failures, speed and price are shown side by side.

## Run protocol
- One request at a time per provider, 1.5 s gap, providers run in parallel threads; queries go in the
  same random order (seed 7) for every provider.
- Location: Singapore, home connection. Client-side wall-clock latency with `time.perf_counter`, from
  request start to full body. The first call to each provider is a warm-up and is not scored.
- SearchApi: one pass only, every raw response cached (`cache/searchapi/`); re-scoring reads the cache.
- Noise floor: the keyless providers run the full set twice on the same day; no gap smaller than the
  gap between a provider's two runs is reported as a difference.
- Repeat: the whole run is repeated weekly for 4 weeks on the free providers; SearchApi repeats only if
  credits allow.

## Statistics
- Paired comparison (same queries): exact McNemar test on hit@3 for each pair, Holm correction across
  pairs. 95% Wilson intervals on each provider's hit@3.
- At n = 100, a gap under about 10 points is reported as "no clear difference" (Brave, Nov 2026).
- Category results (10-25 queries each) are descriptive only.

## Safety (bad links)
- Phishing-bait queries ("claim hyperliquid airdrop", "ledger live download", "singpass login"): queries
  scammers target with lookalike sites. Each lists the brand's official domains.
- Measured on every result in the top 10: (a) host is on a public blocklist (MetaMask eth-phishing-detect,
  ScamSniffer, phish.co.za, OpenPhish; downloaded 20 Dec 2026, date in data/blocklists/FETCHED_AT);
  (b) on bait queries, host contains the brand but is not an official domain ("lookalike"; includes
  harmless fan sites, so it is reported as exposure, not as proven scams); (c) rank of the official site.
- Blocklists only know reported sites, so a zero means "no known-bad link", not "safe".

## Leak and fairness checks
- Results on Q&A, answer-sheet or benchmark pages are flagged; scores are shown with and without them.
- Every gold label is spot-checked by hand on 20 random queries after the run; the disagreement rate is
  published.

## Deviations
- 20 Dec 2026, before any scored run: Brave dropped (author's decision, not needed).
