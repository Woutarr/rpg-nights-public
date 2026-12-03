# Product Requirement Document (PRD): Structura Ludis

## 1. Vision & Strategic Intent

**Core vision**

Structura Ludis helps tabletop RPG clubs run recurring **game nights**: organisations publish a schedule, GMs propose tables, and players book seats without double-booking or calendar chaos.

**Problems we solve**

- **Fragmented planning:** Spreadsheets and chat threads do not enforce venue capacity or player overlap rules.
- **Opaque hosting:** Clubs need clear GM workflows (draft → publish) and org-level oversight.
- **Trust at the door:** Age limits and roster visibility before players commit a seat.
- **Multi-club hosting:** One platform instance serves many organisations with scoped admin access.

### 1.1 Design principles

- **i18n first:** UI strings live in locale files (`en`, `nl`; `fr` maintained for email/back-end where needed).
- **UTC in storage:** Occurrence windows and bookings are timezone-aware in the API; display and emails use each organisation’s IANA timezone; account locale stays per user.
- **Organisation-scoped permissions:** Hosting and club admin are membership roles, not global flags.

---

## 2. Role model

### Global roles

| Role | Description |
|------|-------------|
| **SUPER_ADMIN** | Platform owner; all organisations; user and membership management |
| **USER** | Default account for players and org staff |

### Organisation memberships

Per-organisation roles: **ADMIN**, **GM**, **MEMBER**.

| Org role | Capabilities |
|----------|--------------|
| **ADMIN** | Org settings, venues, series, members; admin panel for that org; may host tables |
| **GM** | Propose and host club night tables for that org |
| **MEMBER** | See private orgs; book tables like any logged-in user |

Details: `doc/roles-and-permissions.md`.

---

## 3. Functional scope (job stories)

### EPIC 0: Platform administration

- **JS.0.1** As a **SUPER_ADMIN**, I manage global users (activate/deactivate, **USER** / **SUPER_ADMIN**).
- **JS.0.2** As a **SUPER_ADMIN**, I create organisations and set visibility (public/private on browse flows).
- **JS.0.3** As a **SUPER_ADMIN**, I assign organisation memberships and org **ADMIN** roles.
- **JS.0.4** As an **org ADMIN**, I open the admin portal for my organisation(s): dashboard, sessions, members, venues, series, game catalogue.

### EPIC N: Organisation & venue setup

- **JS.N.1** As an **org ADMIN**, I define venues, rooms, and physical tables for occurrences.
- **JS.N.2** As an **org ADMIN**, I create **series** (weekly/monthly/one-off) and proposal cut-off rules.
- **JS.N.3** As an **org ADMIN**, I maintain the **game systems** catalogue (categories and games).

### EPIC G: GM proposal & hosting

- **JS.G.1** As a **GM** (org **GM** or **ADMIN**), I draft a night table (title, system, language, age, rich description, occurrence, physical table).
- **JS.G.2** As a **GM**, I publish a table when occurrence, table, and game system are valid.
- **JS.G.3** As a **GM**, I edit or cancel my table; org **ADMIN** may cancel tables in their org.
- **JS.G.4** As an **org ADMIN**, I close a completed table (payments / per-org GM credits where implemented).
- **JS.G.5** As a **GM** (or org **ADMIN** who hosts), I view my org-scoped credits, request redemption toward admin-configured stores, and track request status.
- **JS.G.6** As an **org ADMIN**, I configure GM credit stores, toggle org-wide credit earning, and accept/complete redemption requests.

### EPIC P: Player booking

- **JS.P.1** As a **player**, I browse public organisers and upcoming nights.
- **JS.P.2** As a logged-in player with verified email, I book or cancel a seat on a published table.
- **JS.P.3** As a player, I join a waitlist when a table is full (when waitlist is enabled).
- **JS.P.4** Registration enforces `user.age >= night_table.min_age` when an age limit is set.
- **JS.P.5** My bookings must not overlap on the same occurrence window (server-enforced invariant).

### EPIC A: Authentication & account

- **JS.A.1** Register, login, email verification (bookings gated until verified).
- **JS.A.2** Profile, password, email change, privacy consent.
- **JS.A.3** Password reset and optional “remember me”.

### EPIC E: GDPR & privacy (planned / partial)

- Export, deletion, consent management — tracked on roadmap issues.

---

## 4. Out of scope (removed from this codebase)

The following were removed to focus on club nights:

- Convention **exhibitions**, **zones**, **partners**, and event-scoped roles
- **Game session** moderation workflows for festivals
- **Event requests** and **in-app notification center**
- Live **GROG** import (game catalogue remains manual; legacy columns may exist on `Game`)

---

## 5. Non-functional requirements

- **API:** REST via FastAPI; async SQLAlchemy; repository pattern.
- **Frontend:** Next.js App Router; responsive Tailwind UI.
- **Ops:** Docker Compose for local dev; Alembic migrations; pytest + Jest test gates on PRs.

---

## 6. Success metrics (indicative)

- GM can publish a table end-to-end without admin intervention (happy path).
- Zero overlapping bookings per user per occurrence window in production data.
- Org **ADMIN** can onboard a new venue + series without **SUPER_ADMIN** involvement.