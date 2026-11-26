# Review Sources (Stage 10)

Where review-mining pulls from and how quotes get weighted.

## Sources and weights

| Source | Base weight | Signal quality | API |
|---|---|---|---|
| GitHub issues (own-product) | 1.0 | Highest — the users doing the work | REST v3 |
| Hacker News | 0.9 | High — technical audience, substantive threads | Algolia |
| Reddit (relevant subs) | 0.8 | Medium-high — mixed depth | JSON API |
| Product Hunt reviews | 0.6 | Medium — skewed positive at launch | GraphQL v2 |
| YouTube review-video comments | 0.3 | Low — noisy, often off-topic | Data API v3 |

## Final quote score
```
score = base_weight_source
      * log2(1 + upvotes)
      * recency_factor
      * severity_multiplier
```

Where:
- `recency_factor` = 1.0 if < 30 days, 0.7 if < 180 days, 0.4 if < 1 year, 0.2 if older
- `severity_multiplier` = 1.5 for words matching {crash, broken, charged, lost, unusable, scam, security, breach, bug, data loss}; 1.0 otherwise

## Clustering
Group quotes by theme using a simple tf-idf + token overlap approach
(stdlib only — no model calls in the deterministic script). Themes become
rows in `complaints-ranked.csv`.

## Hard requirements
- Every quote stores: text, source URL, author handle (or `[deleted]`),
  date, upvote count
- Deduplicate on near-identical text (hash first 200 chars after
  normalization)
- No quote without a source URL makes it into output

## Privacy
- Store author handle only if public
- Strip email addresses even if visible in the source (occasional
  Reddit/HN contact info leaks)
- Never store PII beyond public display name

## Ranking subreddit relevance
If `--reddit-query` is passed without specific subs, the script picks:
- r/<product category> (e.g., r/selfhosted, r/dataengineering)
- r/startups, r/entrepreneur, r/producthunt
- Any sub where the product has >5 mentions in past 90 days

## Rate-limit behavior
Each source respects its documented limit. If limit hit, script backs off
and continues with partial data, flagging incompleteness in output.
