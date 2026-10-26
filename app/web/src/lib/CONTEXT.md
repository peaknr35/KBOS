# app/web/src/lib/ — plumbing, no UI

| File | Owns |
|---|---|
| `api.ts` | every request: base URL, bearer token, BYOK headers (`X-Provider`, `X-Provider-Key`) |
| `sse.ts` | SSE-over-fetch parser (POST + headers, which EventSource can't do) |
| `types.ts` | TS mirrors of `factory/contracts/*.schema.json` and API shapes |
| `format.ts` | dates, numbers, money |
| `crypto.ts` | AES-GCM/PBKDF2 key-bundle export/import |
