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
