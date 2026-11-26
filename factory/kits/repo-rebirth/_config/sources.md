# External API Tokens (Stage 10: Review Mining)

Store tokens as environment variables. Do NOT commit them. This file
documents what each stage expects to find in the environment.

## Required
- `GITHUB_TOKEN` — fine-grained PAT, read-only on public repos
  (needed by stages 01 and 10)

## Optional (stage 10 will skip the source if missing)
- `REDDIT_CLIENT_ID` + `REDDIT_CLIENT_SECRET` — script-type app
- `YOUTUBE_API_KEY` — Data API v3, read-only
- `PRODUCTHUNT_TOKEN` — API v2 access token
- (HN uses Algolia public API — no token needed)

## How to set
Add to `~/.config/repo-rebirth/env` (chmod 600):
```
export GITHUB_TOKEN=...
export REDDIT_CLIENT_ID=...
export REDDIT_CLIENT_SECRET=...
export YOUTUBE_API_KEY=...
export PRODUCTHUNT_TOKEN=...
```

Source it before running: `source ~/.config/repo-rebirth/env`

## Rate limits to respect
- GitHub: 5000/hr authed, 60/hr unauthed
- HN Algolia: 10,000/hr, no auth
- Reddit: 60 req/min OAuth, 10 req/min public
- YouTube: 10k units/day default
- Product Hunt: 900 req/15min
