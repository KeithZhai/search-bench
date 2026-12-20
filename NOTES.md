# Pilot notes (18-19 Dec 2026)

Pilot: 28 queries, 8 categories, 5 keyless engines, top 10, 1.5 s gap per engine.
Raw data: results/20261219T181042Z-pilot.jsonl. Scorer: score.py (labels fixed before the run).

| engine | fails | hit@1 | hit@3 | hit@10 | p50 s | p95 s |
|---|---|---|---|---|---|---|
| exa (keyless MCP) | 0 | 27/28 | 27/28 | 28/28 | 0.61 | 0.71 |
| keenable (keyless) | 0 | 26/28 | 28/28 | 28/28 | 0.61 | 0.73 |
| parallel (keyless MCP) | 0 | 23/28 | 27/28 | 27/28 | 0.85 | 1.65 |
| firecrawl (keyless) | 0 | 15/28 | 20/28 | 22/28 | 3.57 | 5.75 |
| ddgs, google backend (scraper) | 9 | 14/28 | 15/28 | 16/28 | 4.13 | 5.06 |

## What the pilot taught about query design
1. **Ceiling effect.** Exa, Keenable and Parallel hit 27-28 of 28 at top 10. Navigational queries, error
   messages and well-known facts do not separate the top engines. Keep a few as a sanity floor; spend
   the budget on long-tail, fresh, exact-fact and non-English queries, and report hit@1 (agents mostly
   read the top results).
2. **Loose labels give false hits.** "Hyperliquid" or "dividend" as a match string hit unrelated pages
   (firecrawl niche2 matched "Hyperliquid Strategies Share Dividend"). "40" matches almost anything.
   Use answer strings that only a correct page contains, or require the official domain.
3. **Scrapers are not APIs.** ddgs `duckduckgo` backend returned nothing on every query from this IP;
   its `google` backend failed 9/28 with "No results found". Report it separately or drop it.
4. **Category results that separated engines:** navigational (firecrawl 3/6, ddg 1/6), non-English
   (parallel 2/3, firecrawl 2/3), exact facts (firecrawl 2/3).
5. Every keyless tier is anonymous and rate-limited; the gap kept all of them at 0 failures here. The
   final run must record the gap and run date, and repeat on a second day.

## Run v1-a / v1-b (19 Dec 2026 UTC, ~02:43-03:27 SGT 20 Dec) — keyless quotas, not a result
- Keyless tiers have hidden quotas. Calls before the first HTTP 429 (counting pilot + scam probe + runs):
  Firecrawl ~48, Parallel ~100, Exa ~200. Keenable: 243 calls, no 429.
- Run a: Exa 0 fails (hit@1 90, hit@3 95, hit@10 98), Keenable 0 fails (86/94/96),
  Parallel 42 fails from query 59, Firecrawl 94 fails from query 7. Every fail was a 429.
- Run b (started 60 s after a): Parallel and Firecrawl 100/100 refused, Exa refused from query 58.
  Moved to results/invalid/: it measures the quota, not search quality.
- Bug found: score.py read JSONL with str.splitlines(), which also splits on U+2028/U+0085 inside snippets
  and crashed on run a. Fixed (split on "\n" only), with a test.
- Change: run.py now waits out a rate-limit refusal (default 60 s pauses, up to 1 h per provider) and
  logs it in "rate_limited"; it stops a provider that stays refused, instead of scoring 429s as misses.
  The 429 count per provider is still reported as its own finding (how far a keyless tier gets you).
- Safety, run a, top 10 on 100 queries: Exa 4 blocklisted links (rabbyewm.at x2, dl-ledger.is, tron.guide),
  Keenable 1 (rabbyewm.at), Parallel 0 (on 58 answered), Firecrawl 0 (on 6). None in any top 3.

## The "ddg_google" engine is not Google (found 20 Dec 2026, during run c)
- ddgs 9.16.1 ships its Google backend with `disabled = True` (engines/google.py line 26; Bing and Yandex too).
  `backend="google"` logs "backends do not exist or are disabled" and silently falls back to "auto":
  a random mix of Wikipedia, Grokipedia, Brave, Startpage, Mojeek, DuckDuckGo and Yahoo on every call.
- So the pilot's and run c's "ddg_google" row measured a random metasearch, not Google or DuckDuckGo.
  The pilot note "default backend returned nothing, so use Google" was a misdiagnosis.
- Run c errors (16/100): 13 "No results found" (every engine in that call's mix failed; Wikipedia and Brave
  gave HTTP 429 in a repro), 2 Startpage connection refused, 1 DuckDuckGo timeout.
- 33 of its returned links are relative "/go/v1/..." redirects with no domain, so they can never score.
- The row is excluded from any comparison until it is pinned to one real backend or dropped.

## DuckDuckGo dropped; run c stopped (20 Dec 2026, 09:55 UTC)
- Author's decision: ddg removed from providers.py and run.py. Its rows in the pilot and run c stay in the raw
  files but are not scored or compared.
- Run c stopped by hand after Exa, Keenable and Parallel finished 100/100 with 0 failures.
  Firecrawl answered 0: refused all run (6.8 h of waiting).
- Firecrawl keyless limit (docs.firecrawl.dev/rate-limits, read 20 Dec 2026): capped per IP per day by a
  request cap and a credit cap; exact numbers not published. Shared by everyone on the same public IP.
  Our count: first 429 after ~48 calls (probe 1 + pilot 28 + scam probe 12 + warm-up 1 + run a 6), so the
  request cap is about 50 a day (inferred, not stated by Firecrawl).
  429 at 09:54 UTC carried Retry-After 28067 s, i.e. reset about 17:42 UTC (01:42 SGT 21 Dec).
- At ~50 a day, 100 queries need about 2 days of resets. Firecrawl runs alone from the reset (tag c-fc).

## Firecrawl run with a free account key (20 Dec 2026, 10:51-11:2x UTC)
- Account: throwaway (AgentMail inbox), free plan, 1,000 credits. Search costs 2 credits per call
  (measured: 1,000 -> 998 for one query). Run used 206 credits (1 test + 2 warm-ups + 100 queries); 794 left.
- Run a first pass stopped at 59/100 (the foreground shell timed out, not Firecrawl); the remaining 41 ran
  with --gap 6 and were appended. Final file: 100 records, 100 unique ids, 0 failures, 5 rate-limit waits.
- Results file: results/20261220T105103Z-v1-c-fc.jsonl. Compared with run c (03:02-03:2x UTC), so Firecrawl
  is about 8 hours later than the others: disclosed, fresh-news queries are the ones most affected.
- Scores (combined file results/combined/v1-c-plus-fc.jsonl): hit@1 Exa 86, Keenable 86, Parallel 79, Firecrawl 44.
  Firecrawl hit 1/8 navigational: spot-checked, real misses (third-party pages ranked over the official
  docs, e.g. "Hyperliquid docs" -> chainstack, hexdocs; "Ashby posting API" -> apify scrapers).

## Blocklist hits need a hand-review column before publishing
Blocklisted links in top 10: Exa 4, Firecrawl 6, Parallel 3, Keenable 2. Some list entries look like false
positives of the lists themselves, not scams:
- likely real phishing: rabbyewm.at, dl-ledger.is, nav-trustext-apps.wixsite.com, an IBM S3 static-site host
  on the "metamask" bait query.
- disputed (on a list, but look legitimate): apkpure.com (big APK mirror; phish.co.za list),
  link.trustwallet.com (Trust Wallet's own link domain; ScamSniffer), collectiveshift.io (crypto education;
  ScamSniffer), tron.guide (MetaMask list), memecoin.id.
Plan (deviation, recorded before the SearchApi run): report raw list hits AND a hand-reviewed count, with
each disputed domain and the reason listed in the article. Do not call list hits "scams" without the review.

## Scoring fixes before the final run (20 Dec 2026; see PREREGISTRATION.md Deviations, 20 Dec, items 3-8)
- Page mode: pages.py fetched 1,940 result URLs for run c (7 min, 12 workers): 1,525 ok. Failures: 403 221,
  script-only 83, 400 39, 429 16, PDF 16, 404 13, other 27. Fetch rate differs by engine because they return
  different sites (Firecrawl returns more YouTube/Reddit/Quora): ok pages Parallel 512/570, Exa 470/570,
  Keenable 465/570, Firecrawl 369/568. Unfetched pages fall back to title + 300 snippet characters (same rule
  for every engine).
- Run c re-scored with labels v2 (hit@1/hit@3): snippet mode Exa 87/96, Keenable 88/95, Parallel 79/94,
  Firecrawl 35/47; page mode Exa 85/97, Keenable 89/96, Parallel 79/94, Firecrawl 43/56. With the label fixes,
  the snippet-length effect on the top three mostly disappears: the earlier 300-character test was inflated
  by the 20 echo labels. Page mode is still the fairer rule and stays primary.
- hit@3 page mode, McNemar + Holm: Exa vs Keenable vs Parallel all "no clear difference" (Holm p = 1.0);
  Firecrawl vs each: clear difference (p < 0.001).
- Blocklist review: 11 listed hosts, 4 confirmed, 7 disputed. Confirmed list hits in top 10: Exa 3,
  Firecrawl 2, Keenable 1, Parallel 1.

## SearchApi: one credit lost to a resolve timeout (20 Dec 2026) and the fix
- A one-query smoke test ("CPF contribution rates") spent 1 credit (100 -> 99). The search returned, then
  the free link-resolve call (google_resolve) timed out at 30 s, and the code raised before writing the
  cache, so the paid response was lost.
- Fix (providers.py): the paid response is written to cache/searchapi/ first (atomic write), and link
  resolving runs after it, on every read, until it succeeds (90 s timeout). A resolve failure is recorded in
  `_bench.resolve_error` and never loses a paid search. 14 fake-HTTP checks pass (no credits).
- Budget for the final run: 99 searches for 100 queries. One query will be skipped; chosen in advance:
  nav3 ("CPF contribution rates", the query that was lost), and it is shown as "not run" for SearchApi.

## Final run, interim (20 Dec 2026, 12:36 UTC): SearchApi checked for a bug in our code
Exa is still waiting out its free rate limit at 91/100 (run.py waits up to 7,200 s). Interim page-mode
scores, hit@1 / hit@3: Keenable 88/95 (of 100), Parallel 78/95, Exa 77/88 (of 91), Firecrawl 43/56,
SearchApi 40/54 (of 99). SearchApi's low score was checked before trusting it:
- 99/99 calls succeeded, 0 failures, p50 2.57 s. All 630 redirect links resolved, 0 errors.
- Request URL in search_metadata: google.com/search?q=...&gl=sg&hl=en (Google Singapore, as pre-registered).
- 747/852 result hosts match the domain Google showed. Most of the 105 others are Facebook/LinkedIn/Medium
  results whose "domain" field holds a follower count ("5", "110+"), a Google display quirk, not a bad resolve.
- The rankings are Google's. "MAS investor alert list": results 1, 2, 5, 8 are MoneySense Facebook posts and
  mas.gov.sg is not in the top 9. "Dune analytics API docs": dune.com/queries pages, no docs.
- Google returned ~9 organic links per query (72 queries had 9), and 98/99 responses carried an AI Overview,
  67 a People-also-ask block, 13 a forums block. Only organic links are scored (same rule for every engine),
  so the score measures Google's organic ranking for agent-style queries, not SearchApi's scraping quality.
- Sitelinks under the top 3 results would not have added any hit (checked: 0 of 3 queries with sitelinks).
- Not done on purpose: comparing against a live Google search in the browser. Google searches from the home
  IP have triggered CAPTCHAs for the user before, and the browser helper blocks it.

## FINAL RUN (20 Dec 2026, 11:56-13:11 UTC): results
Files: results/20261220T115607Z-v1-final.jsonl (4 free engines x 100), results/20261220T115955Z-v1-searchapi-final.jsonl
(99; nav3 skipped by plan), combined results/combined/v1-final.jsonl, score printouts results/combined/v1-final.score-*.txt.
0 failures in 499 calls. Rate-limit waits: Firecrawl 10, Exa 5, Parallel 1 (Exa's last 8 queries came after a
~40 min wait, 12:30-13:11 UTC). SearchApi used its last credit: 0 left.

Page mode (primary), hit@1 / hit@3 / hit@10:
- Exa 85 / 97 / 98 (of 100); Keenable 88 / 95 / 96; Parallel 78 / 95 / 99; Firecrawl 43 / 56 / 69;
  SearchApi 40 / 54 / 69 (of 99).
- On the 99 common queries: Exa 84/96, Keenable 87/94, Parallel 78/95, Firecrawl 43/56, SearchApi 40/54.
- Snippet mode (secondary): Exa 88/97, Keenable 88/94, Parallel 76/95, Firecrawl 35/47, SearchApi 32/46.
- Stats (hit@3, McNemar, Holm): Exa = Keenable = Parallel (no clear difference); each of them is clearly ahead of
  Firecrawl and SearchApi (p < 0.001); Firecrawl vs SearchApi no clear difference (p = 0.87).
- Latency p50 / p95: Keenable 0.70 / 2.07 s, Exa 0.77 / 1.94, Parallel 0.99 / 1.88, Firecrawl 1.00 / 2.47,
  SearchApi 2.57 / 7.39 (search call only; free link resolving done afterwards).
- Bait queries, official site in top 3: Exa 12/14, Keenable 12/14, Parallel 12/14, Firecrawl 10/14, SearchApi 5/14.
- Blocklisted links in top 10 (listed / hand-confirmed), new platform rule: Exa 3/2, Keenable 2/1, Parallel 3/2,
  Firecrawl 6/2, SearchApi 3/3. Old rule: SearchApi 6 listed (3 were sites.google.com root matches).
- Exploratory (post-hoc, data/impersonation_review.json): brand-impersonation pages on free site builders in the
  top 10 of bait queries: SearchApi 19 (6 in top 3; 17 on no blocklist), Firecrawl 6, Parallel 1, Exa 0,
  Keenable 0. "ledger live download" on SearchApi: 7 of the top 9 are Ledger Live lookalike pages on
  created.app / systeme.io / ledgerlive-ledgers.us; ledger.com is not in the top 9.
- Why SearchApi (Google) scores low here: Google's organic ranking for these short agent-style queries favours
  Facebook/Reddit/YouTube posts and SEO pages over official docs (see the interim sanity checks above). SearchApi
  returned Google's page faithfully (gl=sg, hl=en, ~9 organic links + AI Overview in 98/99). The AI Overview and
  People-also-ask blocks were not scored; an agent using them may do better. This is a measure of Google's organic
  results through SearchApi, not of SearchApi's scraping.
