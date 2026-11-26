## Unreleased — Context capsules (M68)

- **Take a piece of work to another AI with one ID.** Under an answer in Ask, **Save snapshot** keeps the question and
  answer as saved context (`ctx_…`). **Continue with another model** starts a new chat that carries it to any model
  you pick. In Claude Code or any MCP tool, `save_context` / `load_context("ctx_…")` do the same. Apps that can't
  connect get `kbos capsule show ctx_… --paste`, or `--ctp` for the Context Transfer Protocol format.
- **Every Claude Code answer gets a receipt ID.** The Stop hook (`kbos connect claude-code --hook`) writes a pointer
  only, never the text. `kbos capsule save --from rcpt_…` keeps one.
- **It never decides for you.** Nothing becomes a capsule by itself.
  - An earlier AI answer is always marked unverified.
  - Capsules never reach memory unless you promote an item, and AI suggestions wait for your review.
  - Each snapshot keeps the one it continues, so the history shows which model said what.
  - Share links end on their own (`kbos capsule share`). Revoking ends them at once.
- **Tested honestly, and it didn't win on memory.** On 6 made-up handoffs with a local model, a capsule kept the same
  constraints as an 80-word pasted summary (18 of 20) and used more tokens. Its gain today is less typing and a handoff
  you can check, not better recall.

