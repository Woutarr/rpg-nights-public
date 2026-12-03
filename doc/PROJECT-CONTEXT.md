# Structura Ludis — Project Context

## Overview

**Structura Ludis** is an open-source platform for **club night** tabletop RPG scheduling: organisations, recurring nights, venue tables, GM proposals, and player bookings.

### Core vision

Reduce friction between “who’s running what tonight?” and a reliable seat at the table, with org-scoped staff permissions and enforceable schedule rules.

### Problems solved

- Double bookings and overlapping player schedules on the same night
- Scattered GM proposals without publish/moderation state
- Org-specific venues, series, and member roles in one place

---

## Documentation

| Document | Location | Purpose |
|----------|----------|---------|
| PRD | `doc/PRD.md` | Job stories and scope |
| User guides | `doc/guides/README.md` | End-user guides per role |
| Roles | `doc/roles-and-permissions.md` | Global + org permissions |
| Database schema | `backend/doc/database-schema.mmd` | ERD |
| AI instructions | `AGENTS.md` | Dev workflow, invariants |

---

## Functional epics (current product)

| Epic | Focus |
|------|--------|
| **0** | Super admin: users, organisations, memberships |
| **N** | Org setup: venues, series, game catalogue |
| **G** | GM: draft/publish/cancel night tables |
| **P** | Players: browse, book, waitlist, age checks |
| **A** | Auth, profile, email verification |
| **E** | GDPR (roadmap) |

Convention/exhibition/partner flows are **not** part of this repository.

---

## Tech stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Frontend | Next.js, TypeScript, Tailwind CSS, next-intl (`en`, `nl`) |
| Database | PostgreSQL 16 |
| Queue | RabbitMQ (infra present; club-night paths may use lightly) |
| Infra | Docker Compose |

---

## Architecture: Clean Architecture / DDD

```
backend/app/
├── main.py                 # FastAPI entry
├── core/                   # Config, DB, email templates
├── domain/
│   ├── organization/       # Organisation, memberships
│   ├── user/               # User, auth
│   ├── night/              # Series, occurrences, tables, bookings
│   ├── game/               # Categories, games
│   └── shared/             # Enums, mixins
└── api/v1/endpoints/       # REST controllers
```

---

## Business invariants

1. **No schedule conflicts:** A user’s club-night bookings must not overlap on the same occurrence window.
2. **Ownership:** Night tables belong to an organisation’s series and venue resources.
3. **Hosting:** Org **ADMIN** / **GM** (or **SUPER_ADMIN**) for the table’s organisation.
4. **Age policy:** Booking fails when `User.age < NightTable.min_age` if a limit is set.
5. **Timezone:** Persist timestamps in UTC; convert for display.

---

## Email

Transactional email (verification, password reset, etc.) uses Jinja2 templates and `app/core/templates.py` strings (FR/EN). Local dev: Mailpit (`sl-mail`, port 8025).

There is **no** in-app notification center in the current scope.

---

## Developer context

- **Docker-first:** `make up`, `make test-backend`, `make test-frontend`
- **Migrations:** `make db-migrate`; after schema changes run `make db-fixtures`
- **Target deployment:** Container-friendly (Compose today; K8s-ready layout)