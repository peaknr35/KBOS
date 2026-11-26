# Website discovery — configure the factory once

Ask a few at a time, not all at once. Answers get written into the workspace as reference the whole build reads; no feature should ever re-ask them. The mapping to files is shown so you know where each answer lands.

1. **Who visits, and what are they trying to do?** The primary user + their top 1–3 jobs. → `00_brief/brief.md`
2. **What is the one thing this site must do well?** Everything else is secondary. → `00_brief/brief.md` (the north star)
3. **Walk me through the main flow, screen by screen.** → `01_ia/sitemap.md` + `01_ia/flows.md` + the feature list
4. **Who logs in, and what can each role do?** (skip if there's no login) → `_data-model/roles.md`
5. **What data does it revolve around?** The nouns — orders, listings, posts, bookings. → `_data-model/entities.md`
6. **What must be true for it to feel like *this* brand?** Look, tone, any brand rules. → `_design-system/brand.md` + `voice.md`
7. **What stays fixed vs. new per page/feature?** Fixed → factory; new → per-slice specs.
8. **What integrations does it need?** Payments, email, auth provider, AI, storage, real-time. → `_data-model/api-contracts.md` + `04_launch/env.md`
9. **What does "launched and working" look like?** Real payments? Real data? Deployed where? → `00_brief/brief.md` definition of done + `04_launch/`
10. **What already exists to reuse?** Brand assets, a design, an existing repo, sample data. → linked from the factory, one home per fact.
