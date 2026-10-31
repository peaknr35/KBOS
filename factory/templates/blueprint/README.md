# Blueprint: one business process → a system you can build in slices

Fill these in order: problem → workflows → architecture → data model → decisions. Then build the first vertical
slice: a small change that works end to end.

1. **Interview before building.** Ask an AI to act as a product engineer: interview you about the users, today's
   workflow, the bottleneck, the rules, the data, the integrations, the budget and what a failure costs, three
   questions at a time, with no design until the problem is clear. Separate confirmed facts from assumptions.
2. **Two designs, not one.** The simplest that works and a scalable one, compared on effort, cost, security,
   reliability and upkeep. Recommend one, and say what would have to be true for the other.
3. **A critic in a fresh conversation.** "Review this as a skeptical senior engineer: unclear requirements,
   unnecessary parts, permission mistakes, data loss, duplicate actions, missing tests. Rank by impact. Don't
   rewrite it."
4. **Slices, not layers.** "Save a quote and find it after a restart" beats "build the database".
5. **Measure one outcome** before and after (minutes per quote, errors per order). Let it pick the next slice.
