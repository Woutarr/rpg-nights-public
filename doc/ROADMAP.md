# Roadmap & Priorities

This document tracks prioritization decisions and project progress for the **club nights** product scope.
**Last updated**: 2026-11-29

---

## Scope note (2026-11)

Convention features (exhibitions, zones, partners, festival sessions, event requests, in-app notification center, live GROG sync) were **removed from the codebase**. GitHub issues below may still describe the old scope; treat exhibition/partner/session-festival items as **historical** unless reopened for club nights.

---

## Current priorities

### MVP (club nights)

#### Player flow

| Issue | Title | PRD | Notes |
|-------|-------|-----|-------|
| — | Booking & waitlist emails | JS.P.2, JS.P.3 | Transactional email on book/cancel/promote |
| — | My bookings page | JS.P.2 | List upcoming/past bookings |
| — | GM credits earn & redeem | JS.G.5–G.6 | Per-org ledger, admin stores, redemption workflow |
| [#70](https://github.com/lolautruche/StructuraLudis/issues/70) | Waitlist configuration | JS.P.3 | **Join/leave/promotion shipped**; per-series toggle & cap remain |
| [#71](https://github.com/lolautruche/StructuraLudis/issues/71) | Waitlist backend | JS.P.3 | Config fields only |
| [#72](https://github.com/lolautruche/StructuraLudis/issues/72) | Waitlist frontend | JS.P.3 | Series form + booking button |

#### Infrastructure

| Issue | Title | Notes |
|-------|-------|-------|
| [#89](https://github.com/lolautruche/StructuraLudis/issues/89) | Pre-built Docker images | GitHub Actions + ghcr.io |

### Post-MVP

#### Features (club nights–aligned)

| Issue | Title | Notes |
|-------|-------|-------|
| [#74](https://github.com/lolautruche/StructuraLudis/issues/74) | Magic link authentication | Passwordless login |
| [#75](https://github.com/lolautruche/StructuraLudis/issues/75) | Persist theme preference | Theme in DB |
| [#41](https://github.com/lolautruche/StructuraLudis/issues/41) | Multi-language email templates | FR/EN/NL coverage |
| [#97](https://github.com/lolautruche/StructuraLudis/issues/97) | Pagination for admin lists | Users, sessions |
| [#101](https://github.com/lolautruche/StructuraLudis/issues/101) | Sortable columns in admin lists | Admin tables |

#### Deferred / convention-era (not in repo)

| Issue | Title | Notes |
|-------|-------|-------|
| [#108](https://github.com/lolautruche/StructuraLudis/issues/108) | Batch time slots | Exhibition time slots — out of scope |
| [#62](https://github.com/lolautruche/StructuraLudis/issues/62) | Notification center | Removed entity; email-only for now |
| [#38](https://github.com/lolautruche/StructuraLudis/issues/38) | Check-in reminders | Festival sessions — revisit for nights if needed |
| [#100](https://github.com/lolautruche/StructuraLudis/issues/100) | Event-scoped user ban | Exhibition scope — revisit per org if needed |

#### GDPR & Privacy

| Issue | Title | PRD |
|-------|-------|-----|
| [#48](https://github.com/lolautruche/StructuraLudis/issues/48) | Data Access | JS.E.* |
| [#49](https://github.com/lolautruche/StructuraLudis/issues/49) | Account Deletion | JS.E.* |
| [#50](https://github.com/lolautruche/StructuraLudis/issues/50) | Data Portability | JS.E.* |
| [#51](https://github.com/lolautruche/StructuraLudis/issues/51) | Consent Management | JS.E.* |
| [#52](https://github.com/lolautruche/StructuraLudis/issues/52) | Data Retention Transparency | JS.E.* |
| [#53](https://github.com/lolautruche/StructuraLudis/issues/53) | GDPR Request Management | JS.E.* |
| [#54](https://github.com/lolautruche/StructuraLudis/issues/54) | Data Anonymization | JS.E.* |

---

## Recently completed (still relevant)

| Issue | Title | Date |
|-------|-------|------|
| — | Org-scoped URLs, invite registration, auto **MEMBER** join | 2026-11-18 |
| — | Waitlist join/leave and automatic promotion on cancel | 2026-11 (pre-roadmap) |
| [#99](https://github.com/lolautruche/StructuraLudis/issues/99) | Role architecture → global **USER** / **SUPER_ADMIN** + org memberships | 2026-02-02 |
| [#60](https://github.com/lolautruche/StructuraLudis/issues/60) | User settings & profile | 2026-02-01 |
| [#73](https://github.com/lolautruche/StructuraLudis/issues/73) | Email verification on registration | 2026-01-31 |
| [#69](https://github.com/lolautruche/StructuraLudis/issues/69) | Light theme option | 2026-01-31 |
| [#59](https://github.com/lolautruche/StructuraLudis/issues/59) | Authentication pages | 2026-01-30 |
| [#58](https://github.com/lolautruche/StructuraLudis/issues/58) | Frontend foundation | 2026-01-29 |
| [#47](https://github.com/lolautruche/StructuraLudis/issues/47) | Privacy policy consent | 2026-01-28 |

### Historical (convention scope, shipped before removal)

Exhibition/partner/session/GROG/event-request work (issues #7–#8, #10, #55–#56, #61, #77, #92–#96, #105, etc.) — **superseded** by club-night focus; code removed 2026-11.

---

## Design decisions

### Email verification (#73)

- Do not block login; block **night bookings** if email not verified.
- Rate limiting: 60s cooldown via `email_verification_sent_at`.
- Token expiration: 7 days.

### Frontend architecture

- Next.js 14 App Router
- next-intl (`en`, `nl`)
- Tailwind + shared UI components

### Backend architecture

- FastAPI + SQLAlchemy async
- PostgreSQL + Alembic
- Jinja2 email templates

### Role architecture (current)

- **Global:** `SUPER_ADMIN`, `USER`
- **Organisation:** `ADMIN`, `GM`, `MEMBER`
- Platform admin UI: **SUPER_ADMIN** or any org **ADMIN**
- Org-scoped URLs (`/{locale}/{org-slug}/`) with invite registration and auto **MEMBER** join — shipped 2026-11-18

### User settings (#60)

- Profile: name, birth date, locale
- Password / email change with verification
- Remember me and password reset flows

---

## Technical debt

| Issue | Item | Priority | Notes |
|-------|------|----------|-------|
| [#81](https://github.com/lolautruche/StructuraLudis/issues/81) | Migrate passlib → libpass | Low | Before Python 3.13 |
| [#82](https://github.com/lolautruche/StructuraLudis/issues/82) | Upgrade Next.js 14 → 16 | Medium | Plan breaking changes |

---

## Job stories reference

See [PRD.md](./PRD.md).

### Epic legend (current)

| Epic | Name |
|------|------|
| **0** | Platform administration |
| **N** | Organisation & venue setup |
| **G** | GM proposal & hosting |
| **P** | Player booking |
| **A** | Authentication & account |
| **E** | GDPR & privacy |