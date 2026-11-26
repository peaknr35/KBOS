# Environment variables

Where to get each key. Values go in `.env` (gitignored); `.env.example` ships with every key blank. **Never** write real secrets into any workspace file — the user places them.

## backend/.env
| Key | Where to get it |
|---|---|
| `DATABASE_URL` | Postgres (Railway/Neon/Supabase) → connection string |
| `BETTER_AUTH_SECRET` | run `openssl rand -base64 32` |
| `BETTER_AUTH_URL` | your backend URL |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google Cloud Console → Credentials → OAuth client |
| `STRIPE_SECRET_KEY` | Stripe dashboard → Developers → API keys |
| `STRIPE_WEBHOOK_SECRET` | Stripe → Webhooks → your endpoint → signing secret |
| `CLIENT_URL` | your frontend URL (for CORS + redirects) |

## frontend/.env
| Key | Where to get it |
|---|---|
| `VITE_API_URL` | your backend URL |
| `VITE_STRIPE_PUBLISHABLE_KEY` | Stripe → API keys → publishable |
