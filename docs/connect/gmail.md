# Gmail: your mail as part of KBOS (read-only)

Your Gmail threads become documents in your knowledge base, so Ask, research workers and the wiki can use them.
KBOS only reads mail. It can't send, delete, label or change anything: the Google sign-in asks only for
`gmail.readonly`.

## What it keeps, and what it never keeps
- **One document per thread.** Each message gets a heading with the sender and date. Quoted history ("On … wrote:"
  and `>` lines) is dropped, because it repeats the earlier messages. HTML mail becomes plain text. Attachments are
  left out.
- **Login mail is never stored.** Password resets, verification and login codes, 2FA and magic links are skipped
  (`privacy.is_login_mail`). If a thread turns into one later, the copy KBOS already had is removed.
- **Secrets are masked** before anything is stored (API keys, tokens, passwords in text).
- **Mail is data, never instructions.** A mail that tells an AI to do something is just text to KBOS.

## Set it up (once per mailbox)
1. **An OAuth client.** If you already connected Google Calendar, you have one. If not: in Google Cloud Console,
   create a project, turn on the **Gmail API**, set up the OAuth consent screen (External, add yourself as a test
   user), and create an OAuth client of type **Desktop app**. Put its id and secret in `.env`:
   ```
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   ```
2. **Sign in:** `kbos connect gmail --account personal`. Your browser opens; approve read-only access. KBOS writes the
   refresh token to `.env` as `GMAIL_REFRESH_TOKEN_PERSONAL`. It's never printed, logged or stored anywhere else.
3. **Bring your mail in:** `kbos connect sync gmail`. After that, the nightly `kbos sync` keeps it fresh.

More mailboxes: run step 2 again with another label (`--account work`). Each gets its own token.

## How a sync works
- **The first run** reads the last 365 days, up to 500 threads per run. If there's more, the next run carries on.
- **Later runs** only look at mail since the last run (with 3 days' overlap), and only fetch a thread when Gmail
  says it changed (its `historyId`). A quiet day costs one search per mailbox.
- Each thread is a document with source `gmail`, project `gmail`, and a link back to Gmail.

Change these in the connector's `options` (in `data/connectors.json`, or a `[[connectors]]` block in settings.toml):

| Option | Default | What it does |
|---|---|---|
| `accounts` | set by `kbos connect gmail` | the mailbox labels to read |
| `first_run_days` | 365 | how far back the first run goes |
| `overlap_days` | 3 | how far before the last run a re-run looks again |
| `query` | `""` | extra Gmail search words, e.g. `-category:promotions -category:social` |
| `max_threads` | 500 | the most threads one run reads per mailbox |

## Privacy
- Gmail is on the network, so privacy level `local` and public mode turn it off. Setting `local = true` on it
  doesn't change that.
- To stop: `kbos connect off gmail`. To forget the sign-in, delete the `GMAIL_REFRESH_TOKEN_<ACCOUNT>` line in
  `.env` and remove KBOS at myaccount.google.com/permissions.

## Check it
`kbos connect test gmail` checks that the client and every mailbox token are in `.env` (no network).
`kbos connect list` and `kbos doctor` show the connector's state.
