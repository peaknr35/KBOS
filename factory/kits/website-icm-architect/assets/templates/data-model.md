# Data model — the data, written once

Factory. The single home for the shape of every noun, every endpoint, and every role. Features name the entities and endpoints they touch; they never redefine them. When this file and the code disagree, reconcile the same day — model/code drift is the most common decay. Split into `entities.md`, `schema.md`, `api-contracts.md`, `roles.md` for a real app; inline below for a small one.

## Entities

| Entity | Key fields (type) | Relations |
|---|---|---|
| User | id, name, email, role, createdAt | has many {…} |
| {Entity} | {field: type, …} | {belongs to / has many …} |
| {Entity} | {…} | {…} |

> Keep this a table of *shapes*. The runnable schema (Prisma/SQL) lives in `schema.md` / `schema.prisma` and must match this exactly.

## Schema
{Link to or inline the actual `schema.prisma` / SQL. This is what the code generates from.}

## API contracts

| Method | Path | Role required | Request | Response |
|---|---|---|---|---|
| POST | `/…` | {role} | `{…}` | `{…}` |
| GET | `/…?…` | {role} | — | `[{…}]` |
| PATCH | `/…/:id` | {role} | `{…}` | `{…}` |

## Roles & permissions

| Role | Can |
|---|---|
| {admin} | everything |
| {staff} | {actions} |
| {customer} | {actions} |

> Guard both API and UI by role. A feature reads only the rows relevant to its actions.
