# product/ — the app code

The generated application lives here (or in a linked repo). Each feature slice's `CONTEXT.md` says exactly what it writes into this folder.

Expected shape once built:
```
product/
├─ backend/    Express + Prisma (routes/, controllers/, prisma/schema.prisma)
└─ frontend/   React + React Router (app/routes, app/components/<feature>, app/store)
```

Status of the code is derived from the feature specs, not from this file:
- auth, menu → built & verified (code present)
- orders → built (awaiting the human check)
- admin-dashboard → planned (not built yet)

> This is a teaching example — the `product/` code itself is not included so the workspace stays small and walkable. In a real deployment, the code sits here and `04_launch/` ships it.
