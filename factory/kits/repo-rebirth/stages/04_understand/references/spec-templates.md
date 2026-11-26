# Spec Templates for Stage 04

Four markdown skeletons the understand stage fills in. Stable headings so
stage 07 can navigate predictably.

## ARCHITECTURE.md
```markdown
# <Project Name> — Architecture

## One-paragraph summary
<What this project does, in the voice of someone explaining to a peer.>

## Primary entry points
- `<path>` — <what happens when you invoke it>

## Module map
<Annotated directory tree. One line per directory.>

## Data flow
<Information flow: input → transform → output. Numbered list or arrow
diagram. No code.>

## External services / APIs
- <Name> — <role>

## Notable design decisions
<Deliberate choices: caching, concurrency, error handling. Plain English.>

## Open questions
<What the source read did NOT resolve. Flag for user.>
```

## SPEC.md
```markdown
# <Project Name> — Behavior Specification

Per public interface, one block:

## <Interface name>
- Kind: function | endpoint | CLI command | event handler
- What it does: <one sentence>
- Inputs: <type, shape, source>
- Outputs: <type, shape, destination>
- Side effects: <files, network, state>
- Errors: <what can go wrong, how it signals>

Behavior contracts only. No code.
```

## DEPENDENCIES.md
```markdown
# <Project Name> — Dependency Analysis

## Keep
Hard to swap, clearly right call.
| Name | Version | Role | Why keep |

## Swap
Cheap alternatives in user's stack.
| Source dep | Suggested swap | Why |

## Drop
Unnecessary in rebuild.
| Name | Reason |
```

## PROMPTS.md
```markdown
# <Project Name> — Rebuild Prompts

One prompt per module, self-contained.

## Module: <name>
Location in rebuild: `src/<path>`

Build this module. It should:
- <Behavior 1 from SPEC.md>
- <Behavior 2 from SPEC.md>

Inputs: <types and shapes>
Outputs: <types and shapes>
Dependencies: <from DEPENDENCIES.md Keep list>
Constraints:
- Follow `_config/style.md`
- Target stack: <from `_config/stack.md`>
- Do not reference source repo's naming

Done when:
- <acceptance criterion 1>
- <acceptance criterion 2>
```
