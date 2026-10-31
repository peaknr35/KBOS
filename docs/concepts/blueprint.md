# Business blueprint: from a process to a system you can build in slices

The `business-blueprint` team turns one business process (quoting a job, onboarding a customer, weekly reporting)
into a system blueprint and its first vertical slices. It's the workflow from "AI for business system design": it
interviews you before building, compares two designs instead of trusting one, lets a critic attack the plan, and ends
in work you can check.

## Run it

```bash
kbos team run business-blueprint --var process="quoting a kitchen job"
```

Or start it from the Agents screen. Five seats run in order:

| Seat | Writes | What it does |
|---|---|---|
| intake | `intake.md` | searches your notes, then asks what's missing three questions at a time (answer in the dashboard or on Telegram); confirmed facts vs. assumptions |
| problem | `problem.md`, `workflows.md` | who has the problem, measurable success, non-goals; each journey and what happens when a step fails |
| designs | `architecture.md`, `data-model.md` | the simplest design and a scalable one, compared on effort, cost, security, reliability and upkeep, with a recommendation |
| critic | `review.md` | a skeptical senior engineer's ranked findings, each with its fix |
| slices | `decisions.md`, `slices.md` | the decisions (Choice / Why / Trade-off / Revisit when), the first three vertical slices, each added to your board |

## Bring it into KBOS

```bash
kbos blueprint import <run-id>
```

- Each decision in `decisions.md` becomes a **draft** decision. A team proposes; you confirm with
  `kbos decide confirm <id>`.
- Each open question becomes an **unknown** tied to its decision ([unknowns.md](unknowns.md)): research that ends in
  proceed, change or stop.
- Importing twice adds nothing.

## Without KBOS

`factory/templates/blueprint/` holds the same five documents as blank templates, plus the prompts, for any repository.

## Why it's built this way

- **One application and one database** unless a stated requirement rules it out. Big-company diagrams aren't a
  requirement.
- **Two designs**, because the useful lesson is *when* a design fits, not which buzzword wins.
- **Slices, not layers.** "Save a quote and find it after a restart" proves more than "build the database".
- **Drafts, not decisions.** Agents never decide for you.
