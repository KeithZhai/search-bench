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
