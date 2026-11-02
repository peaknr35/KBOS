# Guided troubleshooting (M58)

For "something's wrong" questions, a guess is worse than a good next question. A **playbook** turns your know-how into
checks and causes, and KBOS walks it with you:

1. Each check has answers, and each answer **supports** or **rules out** causes ("gas heater" rules out a tripped
   breaker).
2. KBOS asks the **cheapest useful check** next. Every check has a `cost` (how much effort it takes), and only checks
   that can still change something are asked.
3. It names a cause **only when exactly one is left and its confirming check holds**. Until then it says which check
   would settle it.
4. Readings that disagree stop the walk ("check them again"). When every known cause is ruled out, it says a person
   should take it from there. It never guesses.
5. A fix is a **fix to try**, with the check that shows it worked: never "proven". When it worked,
   `kbos troubleshoot … --approve` saves the cause and fixes as an approved answer.

## Use it
- `kbos troubleshoot --list`: the playbooks (yours in `data/playbooks/`, plus a made-up demo, `no-hot-water`).
- `kbos troubleshoot no-hot-water`: asks one check at a time.
- `kbos troubleshoot no-hot-water --answer heater_type=gas --answer which_taps=all`: give readings you already have.
- In chat, a question that fits a playbook ("the water heater isn't working") shows a hint with the first check.
- Other AI tools can walk it over MCP (`troubleshoot`, read only), and the dashboard over `/api/playbooks`.

## Write one
Copy `factory/templates/troubleshooting/_template.yaml` to `data/playbooks/<id>.yaml`. List the checks someone can
make and the causes you know, each with the check that confirms it and the fixes. Then run
`kbos troubleshoot --check <id>`: it refuses a playbook with an unknown cause, a cause nothing confirms, or a cause
without fixes.
