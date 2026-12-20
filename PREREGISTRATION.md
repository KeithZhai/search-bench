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
| Firecrawl | free account key (1,000 credits; keyless tier used in pilot runs) | limit=10 |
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
- **Primary: hit@3.** A result in the top 3 is on a gold domain, or (page mode, see Deviations 3) its
  fetched page or title contains a gold answer string. Agents mostly read the first few results.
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
- 20 Dec 2026, after runs a-c, before the final run and before any SearchApi call. Written before the
  final run's data exists. Runs a-c are treated as pilot runs; only the final run is reported.
  1. **Firecrawl uses a free account key**, not the keyless tier. The keyless tier allows about 50 calls a
     day per IP (our count, not published), so a 100-query run took days. Free plan: 1,000 credits,
     2 credits per search (measured).
  2. **Rate limits are waited out**, not scored as failures (run.py --rl-pause/--max-wait). Run b was a
     quota measurement, not a search measurement; it is in results/invalid/.
  3. **Primary scoring is now page-based ("page mode").** In runs a-c, 54 of 100 queries were scored on
     answer text in the title or snippet. Median snippet length ranged from 144 (Firecrawl) to 2,130
     characters (Parallel), and capping snippets at 300 characters moved hit@1 by up to 24 points, so the
     old rule partly measured snippet length. New rule: answer strings are checked in the fetched page
     text of each result (pages.py; same page text whatever engine returned the URL). When a page cannot
     be fetched, the title plus the first 300 snippet characters are used, and the fetch rate per engine
     is published. Snippet mode is still reported as a secondary result.
  4. **Labels v2 (28 queries, marked `label_v: 2`).** (a) 20 answer strings were already in the query
     text, so any page that repeated the query matched; they now need a fact from the source page (e.g.
     "MyRepublic" + "NRIC"). (b) 5 short numbers ("2.5%", "5,400", "15,300") now need the topic word too.
     (c) scam9 accepted only chainabuse.com; it now also accepts IC3, the FTC, Etherscan's report page
     and ethereum.org's scam page. scam11 also accepts the main honeypot checkers. (d) docs.dune.com now
     redirects to dune.com/docs, so both are accepted. Every changed label was re-checked against its
     source page on 20 Dec 2026 (28/28). The full diff is in git.
  5. **Domain labels match by host and path**, not by substring (score.on_domain), so
     "evil-cpf.gov.sg.example" no longer counts as cpf.gov.sg.
  6. **Blocklist hits are hand-reviewed** (data/blocklist_review.json). Each listed host is marked
     confirmed or disputed with a reason. Both raw list hits and confirmed hits are published.
  7. **Noise floor and weekly repeats are dropped** (author's decision: this is a writing sample, not a
     production evaluation). Instead, the article says that one run is one snapshot. Runs a and c showed
     2 to 13 of 100 queries changing at #1 between runs of the same engine.
  8. **Final run:** all five providers start at the same time, so news queries see the same day.
     Results pages are fetched right after the run.
- 20 Dec 2026, during the final run (before any scoring of it):
  9. **SearchApi link resolving moved after the run.** In the final run, the free Resolve API answered
     "not ready" and the search worker waited inside each query, so SearchApi did 2 queries in about
     4 minutes while the others did 100. The SearchApi worker was stopped between queries (every paid
     response was already cached; no result lost) and restarted with SEARCHAPI_DEFER_RESOLVE=1: search only,
     cached at once. searchapi_resolve.py then resolved all 630 redirect links from the cache (0 failures,
     no credits). The stopped attempt is in results/invalid/. SearchApi's run started 4 minutes after the
     others (11:59:55 vs 11:56:07 UTC) and finished at 12:07:53 UTC.
  10. **SearchApi ran 99 queries, not 100.** One credit was lost in the smoke test (see NOTES.md). nav3 was
     chosen in advance to be skipped; it is reported as "not run" for SearchApi, and paired comparisons
     with SearchApi use the 99 common queries.
  11. 16 SearchApi results point at google.com hosts (Play Store app pages, Safe Browsing report pages,
     sites.google.com pages). These are real destinations, not unresolved redirects.
- 20 Dec 2026, AFTER seeing the final run's scores (so these are labelled post-hoc in the write-up):
  12. **Blocklist platform-root fix.** ScamSniffer and phish.co.za list the bare host `sites.google.com`, so
     every Google Sites page counted as blocklisted, including a school maths page. A platform root no longer
     counts (safety.blocked), and more free site builders were added to the platform list (readme.io,
     b12sites.com, created.app, systeme.io, mmm.page, webflow.io, framer.website; none of their roots is on
     a list). Effect on the final run: exactly 3 SearchApi URLs changed from listed to not listed (all three
     on sites.google.com); no other provider changed. Two of the three are Rabby-wallet pages that are
     likely phishing, so they are counted in item 13 instead. Both counts (old rule, new rule) are published.
  13. **Exploratory: site-builder impersonation on bait queries.** Not pre-registered. Defined after seeing
     that most fake wallet pages in SearchApi's (Google's) results are on free site builders and on no
     blocklist. Rule: a top-10 result for a bait query, hosted on a free site builder, whose host imitates
     the brand. "confirmed" = page title claims the brand's wallet/app when fetched on 20 Dec 2026; "likely"
     = page gone (404) or script-only. Hand list in data/impersonation_review.json.
