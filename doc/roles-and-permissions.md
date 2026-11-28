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

Logged-in users see organisation context in the header next to **Structura Ludis**:

- **One organisation:** no switcher; navigation and data are scoped to that org (URL `/{org-slug}/...`).
- **Multiple organisations:** a dropdown lists memberships; changing selection navigates to the same route under the chosen slug and persists the choice in `localStorage` for unscoped routes (`/my/bookings`, `/my/history`, `/admin/*`).
- **SUPER_ADMIN:** dropdown lists all organisations plus **All organisations** (global club nights and admin session filters); platform pages **Users** and **Organisations** stay global.

Admin menu visibility and org-scoped admin actions use the **active organisation** (or any org **ADMIN** membership when SUPER_ADMIN has **All organisations** selected).

| Area | Guest | USER | Org ADMIN / GM | SUPER_ADMIN |
|------|-------|------|----------------|-------------|
| Club nights | Yes | Yes | Yes | Yes |
| Settings | No | Yes | Yes | Yes |
| Admin | No | No | Org **ADMIN** for active org | Yes |

### Admin panel navigation

`frontend/src/app/[locale]/admin/layout.tsx` uses a grouped sidebar:

- **Organisation:** night sessions, **session history** (read-only datagrid of past tables), night series, venues, members, organisation settings (header icon upload; scoped via org switcher in the sidebar).
- **Messaging → Channels:** Discord and WhatsApp integrations (`/admin/messaging/channels`).
- **Messaging → Messages:** per-message schedules and previews (`/admin/messaging/messages`).
- **SUPER_ADMIN → Platform:** users (`POST /api/v1/admin/users` invite-by-email), organisations, **game systems catalog** (merge, image URL or upload), messaging overview.

**Messaging:** Org **ADMIN** links channels and configures each message type (languages, send time, target channels). **SUPER_ADMIN** can request WhatsApp setup, revoke sessions, override opt-out, and edit group/send time via `GET/POST /api/v1/admin/messaging/*`; org admins complete QR linking on the phone.

Non-admins are redirected away from `/admin`. Org admin scope uses `GET /api/v1/users/me/organization-memberships` in the auth context.

---

## Guest (not logged in)

**See:** Home, club nights (public organisers, open occurrences, published tables), published night table details (limited roster).

**Do:** Register (via organisation invite link or global register with organisation choice), login, browse.

**Org URLs:** Each organisation has routes under `/{locale}/{org-slug}/` (landing, login, register, club nights). Registering through `/{locale}/{org-slug}/auth/register` creates a **MEMBER** membership for that org automatically.

**Cannot:** Book night seats, propose tables, or access admin.

---

## USER (default global role)

**See:** Everything a guest sees; on published night tables when logged in: GM and player lists (per visibility rules).

**Do:**

- Book, cancel, or waitlist on published club night tables (verified email required).
- Account settings.

With org **GM** or **ADMIN** membership: suggest and host club night tables for those orgs.

**Cannot:** Admin UI unless org **ADMIN** or **SUPER_ADMIN**.

---

## Org ADMIN (membership, global USER)

**See:** Admin area scoped to organisations where the user has org **ADMIN**.

**Do:**

- Org GM hosting capabilities.
- Cancel night tables in org; close tables (payments, store credits) where implemented.
- CRUD venues, rooms, physical tables, night series.
- Manage org members (**GM** / **MEMBER**; not org **ADMIN** assignment—that is **SUPER_ADMIN**).

---

## SUPER_ADMIN

Full platform access: all orgs, user global roles (**USER** / **SUPER_ADMIN**), organisation memberships, and unrestricted night operations where implemented.

---

## Session history (past club nights)

A **past** table is one whose occurrence has ended (UTC), and the table and occurrence are not cancelled.

| Audience | UI | API |
|----------|-----|-----|
| **Player** | `/my/history` → **Played** tab | `GET /api/v1/nights/history/played` (confirmed bookings only) |
| **GM / org ADMIN** | `/my/history` → **Ran as GM** tab (if host-capable) | `GET /api/v1/nights/history/hosted` |
| **Org ADMIN** | `/admin/history` datagrid (own orgs) | `GET /api/v1/nights/admin/history` |
| **SUPER_ADMIN** | Same datagrid, all orgs + org filter | Same, optional `organization_id` |

**Detail popup** (`GET /api/v1/nights/history/tables/{id}`): accessible to **SUPER_ADMIN**, org **ADMIN** of the table’s org, the host, or a user with a **CONFIRMED** booking on that table. Payment flags on players are visible to hosts and admins only.