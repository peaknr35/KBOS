# integrations/ — outside services (all optional, all off until configured)

## File map
| File | What it does | Turn it on |
|---|---|---|
| `notion.py` | Reads pages shared with your Notion integration into the knowledge base | `NOTION_TOKEN` in .env, share pages with the integration, `kbos ingest notion` (or Knowledge → Sync Notion) |
| `whatsapp.py` | Chat with KBOS from WhatsApp: questions, `/remember`, `/today`, `/research`, board capture `/task`, `/agent`, `/board` | Meta app + Cloud API number; `WHATSAPP_*` in .env; `[integrations] whatsapp_enabled = true`, `whatsapp_allowed_numbers = ["<your number>"]`; webhook URL `https://<host>/api/integrations/whatsapp/webhook` (needs public HTTPS, e.g. a Cloudflare Tunnel) |
| `google.py` | Calendar read/create, Google Docs export | OAuth Desktop client → `GOOGLE_CLIENT_ID/SECRET` in .env → `kbos google-auth` → paste refresh token; `[calendar] google_enabled = true` for Calendar |

The Obsidian plugin lives in `app/packages/obsidian-plugin/` and talks to the normal REST API.

## Invariants
- Incoming WhatsApp messages: HMAC signature checked on the raw body before parsing; allow-listed senders only;
  each message id handled once. The webhook is the only route without bearer auth.
- Google scopes are minimal (`calendar.events`, `drive.file`); calendar event ids derive from the idempotency key.
- All disabled in privacy level `local` and in public mode.

## Verify
`pytest quality/tests/unit/test_tools.py -k "notion or whatsapp or gdocs"`
