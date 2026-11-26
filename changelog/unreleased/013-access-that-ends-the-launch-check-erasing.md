## Unreleased — Access that ends, the launch check, erasing a person (M65)

- **Access that ends.** Keep computer access at "read" and grant more for one written job:
  `kbos grant computer commands --job "list the files in Downloads older than 90 days" --for 2h`. It ends at the time
  limit, when the job's run finishes, or when you end it (Connections → This computer). A connector marked
  `needs_grant` (money, banking) is hidden until you grant it for one job. Anything off the allow-list still asks
  first, and no AI tool can grant itself access.
- **The launch check** for what you build: `kbos launch check <folder>` goes through 49 items (the security basics,
  data, operations, and business protection: insurance, platform terms, a privacy policy that matches what the app
  collects, a real delete path). Each gap comes with the exact prompt to give your AI. `kbos launch prompts <folder>`
  prints just those.
- **What KBOS stores, and erasing a person.** `kbos privacy report` writes this install's privacy statement from what
  it really does. `kbos privacy erase "<name>" --preview`, then `--yes`, removes everything about one person and
  keeps a receipt without the name. Conversations can now be deleted one by one.

