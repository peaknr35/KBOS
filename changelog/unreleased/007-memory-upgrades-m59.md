## Unreleased — Memory upgrades (M59)

- **Long chats keep their thread.** After the last 6 messages, older turns are folded into a short summary by the
  cheap model (after the answer, never slowing it) and sent in front of the recent messages.
- **`[memory] recency_decay = true`** lets recall weigh freshness by kind (threads fade in weeks, facts over a year)
  and how a memory helped before. Off by default: the current evals show no difference yet.

