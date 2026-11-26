# Your iPhone: notes, ideas, reminders and calendar into KBOS

On your computer, "This computer" says what KBOS may do there. **This phone** does the same for your iPhone, with
four levels you pick on the dashboard (Connections → This phone), in Pocket, or with `kbos phone access <level>`:

| Level | What KBOS gets |
|---|---|
| **Off** | nothing |
| **Capture** (the default) | what you send: the Share sheet and "Hey Siri, save to KBOS": notes, ideas, links, "remember that…" |
| **Sync** | also one Notes folder, one Reminders list and the next 7 days of your calendar, read-only. Nothing on the phone changes |
| **Act** | also suggests reminders for promises you made that are coming due. Your phone asks before adding each one |

**How it works.** An iPhone app can't read your Notes or Reminders, but Apple's **Shortcuts** app can, and it can
send them to KBOS. They go over your tailnet, the same way Pocket does ([phone.md](phone.md)). Your Tailscale login
signs them in, so no token or password sits on the phone. Tailscale must be on when a Shortcut runs.

In everything below, `https://YOUR-PC.ts.net` is your phone address without `/pocket` (`kbos phone` prints it).

## 1. "Save to KBOS" (Capture): Share sheet and Siri
1. Open **Shortcuts** → **+** → name it **Save to KBOS**.
2. Tap **ⓘ** → turn on **Show in Share Sheet**. Under Receive, keep **Text**, **URLs** and **Safari web pages**.
   Set "If there's no input" to **Ask For Text** (Siri then lets you dictate).
3. Add **Get Contents of URL**:
   - URL: `https://YOUR-PC.ts.net/api/phone/capture`
   - Method **POST**, Request Body **JSON**, one field: `text` (Text) = **Shortcut Input**
4. Add **Show Notification** with **Contents of URL** if you want a confirmation.

Use it: Share → **Save to KBOS** from any app, or "Hey Siri, save to KBOS" and say your idea. A note goes into your
notes. "Remember that I prefer…" goes to memory, and waits for your approval when your trust level asks it to.

A Shortcut that POSTs straight to `/api/memory` instead must send `"as_owner": true` in the JSON to count as you;
without it KBOS treats the call as an app, which can only propose replacing a fact you kept
([rest-api.md](rest-api.md#who-a-memory-write-is-from)).

## 2. "KBOS sync" (Sync): one Notes folder, one Reminders list, your next 7 days
In Notes, make a folder called **KBOS** for what you want KBOS to know; in Reminders, a list called **KBOS**. Only
those are sent.
1. New shortcut **KBOS sync**.
2. **Find Notes** where *Folder* is *KBOS* → **Repeat with Each** → inside the loop, a **Dictionary**:
   `title` = Repeat Item › Name, `body` = Repeat Item › Body, `created` = Repeat Item › Creation Date,
   `modified` = Repeat Item › Last Modified Date → after the loop, **Set Variable** `Notes` to Repeat Results.
3. **Find Reminders** where *List* is *KBOS* and *Is Completed* is off → **Repeat with Each** → **Dictionary**:
   `title` = Title, `due` = Due Date, `notes` = Notes → **Set Variable** `Reminders` to Repeat Results.
4. **Find Calendar Events** where *Start Date* is in the next 7 days → **Repeat with Each** → **Dictionary**:
   `title` = Title, `start` = Start Date, `location` = Location → **Set Variable** `Events` to Repeat Results.
5. **Get Contents of URL** `https://YOUR-PC.ts.net/api/phone/sync`, Method **POST**, Request Body **JSON**:
   `notes` (Array) = Notes, `reminders` (Array) = Reminders, `events` (Array) = Events, `folder` = KBOS,
   `reminders_list` = KBOS.
6. Make it automatic: **Automation** tab → **+** → **Time of Day** (e.g. 7:00, daily) → **Run Immediately** → KBOS
   sync.

Each note becomes a document in your knowledge (project **iPhone**). The same note is updated in place, never
duplicated. Ask "what were my Harbor ideas?" and it's cited like any other source. Reminders and the next 7 days
are rewritten each sync, so finished ones drop out.

## 3. "KBOS reminders" (Act): promises coming due
1. New shortcut **KBOS reminders**.
2. **Get Contents of URL** `https://YOUR-PC.ts.net/api/phone/outbox` (GET).
3. **Repeat with Each** item → **Choose from Menu**, prompt = Repeat Item › title, options **Add** and **Skip**:
   - **Add**: **Add New Reminder** (title = Repeat Item › title, due = Repeat Item › due, list KBOS), then
     **Get Contents of URL** `https://YOUR-PC.ts.net/api/phone/outbox/` + Repeat Item › id, POST, JSON
     `status` = `added`.
   - **Skip**: the same URL with `status` = `skipped`.
4. Automate it (Time of Day, 8:00) or say "Hey Siri, KBOS reminders".

Each promise is suggested once. Nothing is added to your phone unless you tap Add.

## Check it
`kbos phone` (or Connections → This phone) shows the level, when each kind last came in, how many notes and lists
are in your knowledge, and the reminders waiting on the phone. A Shortcut that gets "403" is above the level you
chose. Raise it there, or keep it where it is.
