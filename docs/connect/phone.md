# Pocket Mission Control: KBOS on your phone

Check on your agents, answer what they're waiting on, and start a team or a loop from anywhere: the gym, a coffee shop,
the train. Nothing is opened to the public internet.

## The three layers
1. **The station.** KBOS running on your PC as usual (`kbos up`).
2. **The wire.** [Tailscale](https://tailscale.com) joins your PC and your phone into one private, encrypted network
   (a *tailnet*). It serves KBOS at a private `https://<your-pc>.<tailnet>.ts.net` address with its own certificate.
   Only devices signed in to your account can reach it.
3. **The phone.** Open that address and add it to your home screen, and it opens like an app at KBOS's **Pocket**
   screen.

Your **Telegram bot** (the one you set up for storage) also pings you when something waits on you, so you don't have
to keep the page open.

## Set it up (about 10 minutes)
1. **Make a free Tailscale account** at tailscale.com.
2. **Install Tailscale on this PC** from tailscale.com/download, open it and sign in. You do this yourself: KBOS never
   installs software or signs in for you.
3. **Serve KBOS to your tailnet:**
   ```
   kbos remote tailscale
   kbos up --restart
   ```
   - The first command checks Tailscale, runs `tailscale serve` to KBOS's phone door (127.0.0.1:8789) and saves your
     tailnet name and login in `settings.toml` under `[remote]`. It prints your address.
   - The restart opens the door.
   - If it says HTTPS certificates are off, turn them on in the Tailscale admin console (DNS → HTTPS Certificates)
     and run it again.
4. **Install Tailscale on your phone** (App Store / Play Store) and sign in with the **same account**.
5. **Turn Tailscale ON** in the phone app. This is the step everyone misses.
6. **Open `https://<your-pc>.<tailnet>.ts.net/pocket`** on your phone, with `https://` at the start. Or skip the
   typing: scan the QR code that `kbos remote tailscale` prints (again any time with `kbos remote qr`), or the one
   on **Settings → Your phone** in the dashboard. Then Share → **Add to Home Screen**.

No token to paste: on the phone door, KBOS recognises your Tailscale login. The QR code holds the address only,
never a token, so a photo of it gets nobody in.

## Capture from anywhere
- **The Capture box** on Pocket: type or paste a note or a link and tap **Save to KBOS**. It lands in your notes
  (title `Captured: …`), searchable at once. Start it with "Remember that…" and it's saved as a memory instead.
- **Share → KBOS** from any app (Android, once KBOS is on your home screen): a page, a link or selected text goes
  straight in the same way. iPhone doesn't offer installed web apps in the share sheet; use the Shortcut below.
- Links are kept as links: KBOS never fetches the page for you from a capture.

## Shortcuts: "Hey Siri, ask my brain" (REST API)
These call KBOS on its tailnet address, so the phone needs Tailscale on. They use no token on the tailnet door.

| Shortcut | iPhone Shortcuts: "Get contents of URL" | Android (Tasker / HTTP Shortcuts) |
|---|---|---|
| **Remember** | POST `https://<pc>.<tailnet>.ts.net/api/pocket/capture`, JSON `{"text": "Remember that <Ask for Text>"}` | the same POST, body from a text prompt |
| **Capture** | Share sheet input → POST `/api/pocket/capture`, JSON `{"text": "<Shortcut Input>"}` | share-to target → the same POST |
| **Ask** | POST `/v1/chat/completions`, JSON `{"model": "kbos", "messages": [{"role": "user", "content": "<Ask for Text>"}]}`, then "Get dictionary value" `choices.1.message.content` → Speak | the same; read `choices[0].message.content` |
| **Today** | GET `/api/memory/today` → Show result | GET → notification |
| **Remember this** (as you) | POST `/api/memory`, JSON `{"text": "<Ask for Text>", "as_owner": true}` | the same POST |

`as_owner: true` marks it as your own word, so it can replace what KBOS kept (your Tailscale login allows it). Without
it a POST to `/api/memory` counts as an app and only proposes a change. The capture routes need no flag.

Every endpoint is in [rest-api.md](rest-api.md).

## Alerts and answers on Telegram
With `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHANNEL_ID` in `.env` (already there if Telegram storage works), alerts are on
by default.
- **What arrives:**
  - every item waiting on you (a tool approval, a plan to approve, a worker's question, a held report, a council's
    board);
  - each team, loop or run that finished or failed;
  - the daily budget cap pausing work.
- **Answering:**
  - Tap **Approve / Deny / Accept / Reject** on the message.
  - For a question, *reply* to its message with your answer.
  - Send `/inbox` for the list.
- **Edits:** handled items are edited to "✓ Handled", even when you dealt with them in the dashboard.
- `kbos notify test` sends one message to check it works.
- `[notify] quiet = "23:00-07:00"` holds alerts overnight.
- `[notify] telegram = "off"` turns them off.

## Common mistakes
- **Tailscale is off in the phone app.** Nothing connects without it.
- **The address has no `https://`.** The page won't load.
- **Different accounts on the PC and the phone.** Both must be the same Tailscale account, and KBOS only lets in
  the login `kbos remote tailscale` saved.
- **KBOS wasn't restarted** after `kbos remote tailscale`, so the phone door isn't open yet. `kbos doctor` shows it.

## Security, plainly
- **Is this exposed to the internet?** No. The address only exists inside your tailnet, and Tailscale encrypts
  everything end to end. No router settings, no open ports, no domain.
- **Who counts as me?** On the phone door only, a request counts as you when Tailscale says it comes from your login
  and it's addressed to your tailnet name. Anything else there is refused. The normal port is unchanged: it still
  needs your API token.
- **The honest limit.** A program already running on this PC could connect to the phone door and claim your login.
  That's the same trust you already give software on this machine, which could read KBOS's data folder directly.
- **Telegram.**
  - Buttons carry a signature only KBOS can make, and KBOS only reads messages from your own chat.
  - Updates are fetched by polling, so no webhook is opened.
  - If another program already reads your bot's updates, KBOS still sends alerts but leaves replies off, and logs
    why.
- **Turning it off.** `kbos remote off` (then `kbos up --restart`), or switch Tailscale off on either device.

## Your agents, from the phone
The **Pocket** screen shows:
- what's waiting on you, with the buttons;
- who's working;
- **start a team** (pick it, fill its blanks);
- **start a loop** (what to make, plus what "done" means);
- today's spend;
- the latest Agent Daily Log.

Everything else in the dashboard works too, in the phone layout.
