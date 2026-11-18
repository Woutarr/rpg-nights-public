# Roles and permissions overview

Structura Ludis uses **two global roles** on each user plus **organisation memberships**. Staff and hosting for club nights are governed by org memberships, not global flags.

## Global roles

| Role | Purpose |
|------|---------|
| **SUPER_ADMIN** | Platform owner; all organisations; privileged user management |
| **USER** | Default account for players, hosts, and org staff |

Defined in `backend/app/domain/shared/entity.py` (`GlobalRole`). Legacy global **ADMIN** and **GM** were removed; existing users were demoted to **USER** with org memberships preserved.

## Organisation memberships (club nights)

Users can belong to **many organisations** with an org role: **ADMIN**, **GM**, or **MEMBER** (`organization_memberships`).

| Org role | Club nights |
|----------|-------------|
| **ADMIN** | Manage that org (members, venues, series); admin panel scoped to org; host tables |
| **GM** | Host club night tables for that org |
| **MEMBER** | See private org on browse/book flows |

**Visibility:** Public orgs appear for everyone; private orgs only for members (any org role) or **SUPER_ADMIN**.

**Hosting:** **SUPER_ADMIN**, or org **ADMIN** / **GM** on the series’ organisation.

**Platform admin panel:** **SUPER_ADMIN** or any org **ADMIN** membership (`require_org_platform_admin`).

Org **ADMIN** (or **SUPER_ADMIN**) manages members via `GET/POST/PATCH/DELETE /api/v1/organizations/{id}/members`. Only **SUPER_ADMIN** can assign org **ADMIN** via **Admin → Users → Manage** or `PUT /api/v1/admin/users/{id}/organization-memberships`.

Global role changes (`PATCH /api/v1/admin/users/{id}/role`) accept only **USER** or **SUPER_ADMIN**.

## UI navigation (header)

| Area | Guest | USER | Org ADMIN / GM | SUPER_ADMIN |
|------|-------|------|----------------|-------------|
| Club nights | Yes | Yes | Yes | Yes |
| My agenda | No | Yes | Yes | Yes |
| Admin | No | No | Org **ADMIN** only | Yes |

### Admin panel navigation

`frontend/src/app/[locale]/admin/layout.tsx`:

- **Org ADMIN + SUPER_ADMIN:** dashboard, sessions, exhibitions, venues, night series, game systems, members.
- **SUPER_ADMIN only:** users, organizations, event requests.

Non-admins are redirected away from `/admin`. Org admin scope uses `GET /api/v1/users/me/organization-memberships` in the auth context.

---

## Guest (not logged in)

**See:** Home, club nights (public organisers, open occurrences, published tables), exhibition list, published night table details (no host/player roster).

**Do:** Register, login, browse.

**Cannot:** Book night seats, propose tables, access admin or my-agenda.

---

## USER (default global role)

**See:** Everything guest sees, plus my agenda, my events (when exhibition roles are assigned), my event requests; on published night tables when logged in: GM and player lists.

**Do:**

- Book, cancel, or waitlist on published club night tables.
- Book exhibition sessions (validated sessions).
- Propose exhibition sessions: draft, then submit for moderation.
- Submit event requests (verified email required).
- Account settings.

With org **GM** or **ADMIN** membership: suggest and host club night tables for those orgs.

**Cannot:** Admin UI unless org **ADMIN** or **SUPER_ADMIN**.

---

## Org ADMIN (membership, global USER)

**See:** Admin area scoped to organisations where the user has org **ADMIN**.

**Do:**

- Org GM hosting capabilities.
- Cancel night tables in org; close tables (payments, store credits).
- CRUD venues, rooms, physical tables, night series.
- Manage org members (GM/MEMBER; not org ADMIN assignment—that is **SUPER_ADMIN**).

---

## SUPER_ADMIN

Full platform access: all orgs, user global roles (**USER** / **SUPER_ADMIN**), organisation memberships, event request moderation, and unrestricted night/exhibition operations where implemented.
