# Roles and permissions overview

End-user task guides: [`doc/guides/README.md`](guides/README.md).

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
| **ADMIN** | Manage that org (members, venues, series); admin panel scoped to org; host tables; **always** may collect session payments |
| **GM** | Host club night tables for that org; may collect payments when org admin grants **Can collect payments** |
| **MEMBER** | Browse and book club nights for that org; may collect payments when org admin grants **Can collect payments** |

**Club nights (browse/book):** organisations where the user has any membership, or **SUPER_ADMIN** (admin panel).

**Hosting:** org **ADMIN** / **GM** on the series’ organisation (not **SUPER_ADMIN**; platform admins use Admin session tools).

**Platform admin panel:** **SUPER_ADMIN** or any org **ADMIN** membership (`require_org_platform_admin`).

Org **ADMIN** (or **SUPER_ADMIN**) manages members via `GET/POST/PATCH/DELETE /api/v1/organizations/{id}/members`. Org **ADMIN**s may assign any org role (**ADMIN**, **GM**, **MEMBER**) within their own organisation. **SUPER_ADMIN** can also set memberships across all organisations via **Admin → Users → Manage** or `PUT /api/v1/admin/users/{id}/organization-memberships`.

Global role changes (`PATCH /api/v1/admin/users/{id}/role`) accept only **USER** or **SUPER_ADMIN**.

## UI navigation (header)

Logged-in users see organisation context in the header next to the active organisation name (or **RPG Nights** when none is selected):

- **One organisation:** no switcher; navigation and data are scoped to that org (URL `/{org-slug}/...`).
- **Multiple organisations:** a dropdown lists memberships; changing selection navigates to the same route under the chosen slug and persists the choice in `localStorage` for unscoped routes (`/my/bookings`, `/my/history`, `/admin/*`).
- **SUPER_ADMIN:** dropdown lists all organisations plus **All organisations** (global club nights and admin session filters); platform pages **Users** and **Organisations** stay global.

Admin menu visibility and org-scoped admin actions use the **active organisation** (or any org **ADMIN** membership when SUPER_ADMIN has **All organisations** selected).

| Area | Guest | USER | Org ADMIN / GM | SUPER_ADMIN |
|------|-------|------|----------------|-------------|
| Club nights (header) | No (home preview only) | Yes | Yes | **No** (Admin only) |
| My history / My credits | No | Yes (player / host) | Yes | **No** (use Admin sessions and GM credits) |
| Payments | No | When **Can collect payments** | Org **ADMIN**, or GM/MEMBER with flag | Yes (org in scope) |
| Settings | No | Yes | Yes | Yes |
| Admin | No | No | Org **ADMIN** for active org | Yes |

### Admin panel navigation

`frontend/src/app/[locale]/admin/layout.tsx` uses a grouped sidebar:

- **Organisation:** sessions, series, venues, members, **GM credits**, organisation settings (display name and derived invite slug, header icon, waitlist size, event timezone, homepage visibility; scoped via org switcher in the sidebar).
- **Logs:** payment log and session log (org admins and super admins); **email log**, organisation activity, and platform activity (**SUPER_ADMIN** only).
- **Messaging → Channels:** Discord, WhatsApp, and Telegram integrations (`/admin/messaging/channels`).
- **Messaging → Messages:** per-message schedules and previews (`/admin/messaging/messages`).
- **Messaging → Log:** every channel send, scheduled or test, with outcome, error and the exact text sent; filter by channel, outcome and message type (`/admin/messaging/log`, `GET /api/v1/organizations/{id}/messaging/runs`). Org **ADMIN** and **SUPER_ADMIN** only; entries are kept for 90 days.
- **SUPER_ADMIN → Platform:** users (`POST /api/v1/admin/users` invite-by-email; `POST /api/v1/admin/users/{id}/password-reset` emails a reset link for activated users), organisations, **game systems catalog** (merge, image URL or upload, accept or dismiss host-suggested default images when a system has no catalog image yet), messaging overview.

**Messaging:** Org **ADMIN** links channels and configures each message type (languages, send time, target channels). **SUPER_ADMIN** can request WhatsApp setup, revoke sessions, override opt-out, and edit group/send time via `GET/POST /api/v1/admin/messaging/*`; org admins complete QR linking on the phone.

Non-admins are redirected away from `/admin`. Org admin scope uses `GET /api/v1/users/me/organization-memberships` in the auth context.

---

## Guest (not logged in)

**See:** Platform home (`/`) and public club previews there. Direct visits to `/{locale}/{org-slug}/` redirect to home; signed-in users go to game nights or admin per role.

**Do:** Register (via organisation invite link or global register with organisation choice), login.

**Org URLs:** Each organisation has routes under `/{locale}/{org-slug}/` (login, register, game nights). Registering through `/{locale}/{org-slug}/auth/register` creates a **MEMBER** membership for that org automatically.

**Cannot:** Open club nights browse or table detail, book night seats, propose tables, or access admin.

---

## USER (default global role)

**See:** Club nights for organisations they belong to, open occurrences, published tables, and GM/player lists on table detail (per visibility rules).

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
- Cancel night tables in org; close tables (payments, per-org GM credits) where implemented.
- CRUD venues, rooms, physical tables, series.
- Add members by email under **Admin → Members**. An email with no account yet gets an invitation (pending account plus accept-invite link); the membership and role apply as soon as they set a password, and the list shows **Invitation pending** until then.
- Manage org members (including assigning **ADMIN**, **GM**, or **MEMBER**); toggle **Can collect payments** for **GM** / **MEMBER** (org **ADMIN** always collects; flag is locked on in the UI).
- Copy the organisation signup invite link from **Admin → Members** (players register as **MEMBER** via `/{locale}/{org-slug}/auth/register`).
- Send a password-reset email to a member via `POST /api/v1/organizations/{id}/members/{user_id}/password-reset` (**Admin → Members**). The user chooses a new password from the link; org admins cannot reset passwords for **SUPER_ADMIN** accounts.

---

## SUPER_ADMIN

Full platform access: all orgs, user global roles (**USER** / **SUPER_ADMIN**), organisation memberships, and unrestricted night operations where implemented. Can email password-reset links to activated users from **Admin → Users** (`POST /api/v1/admin/users/{id}/password-reset`); pending invites use **Resend invite** instead.

**Archiving organisations:** only **SUPER_ADMIN** can archive (`POST /api/v1/organizations/{id}/archive`), restore (`POST .../restore`), and permanently delete (`DELETE /api/v1/organizations/{id}?confirm_slug=...`) an organisation. Deletion is refused until it has been archived for 90 days. While archived, members lose all access to it.

**Personal player UI:** Header links **My history** and **My credits** are hidden; direct visits to `/my/history` and `/my/credits` redirect to `/admin`. Session history and GM credit management use **Admin → Sessions** (`/admin/sessions`) and **Admin → GM credits** (`/admin/credits`).

---

## Session history (past club nights)

A **past** table is one whose occurrence has ended (UTC), and the table and occurrence are not cancelled.

| Audience | UI | API |
|----------|-----|-----|
| **Player** | `/my/history` → **Played** tab | `GET /api/v1/nights/history/played` (confirmed bookings only) |
| **GM / org ADMIN** | `/my/history` → **Ran as GM** tab (if host-capable) | `GET /api/v1/nights/history/hosted` |
| **GM / org ADMIN** | `/my/credits` (when org credits on or user has balance/history) | `GET /api/v1/users/me/gm-credits` |
| **Org ADMIN** | `/admin/sessions` datagrid (own orgs; upcoming and past) | `GET /api/v1/nights/admin/history` |
| **Payment collector** (org **ADMIN**, or **GM** / **MEMBER** with flag) | Header **Payments** → `/payments` (org-scoped) | `GET /api/v1/nights/payments`, `POST /api/v1/nights/payments/tables/{id}` |
| **SUPER_ADMIN** | Same datagrid, all orgs + org filter (not `/my/history`) | Same, optional `organization_id` |

**Session detail** (`GET /api/v1/nights/history/tables/{id}`): accessible to **SUPER_ADMIN**, org **ADMIN** of the table’s org, the host, or a user with a **CONFIRMED** booking on that table. `/my/history` and `/admin/sessions` show detail in an inline panel beside the list (stacked on narrow viewports). Payment flags on players in that detail are visible to **SUPER_ADMIN** and org **ADMIN** only (hosts and players see the same roster without payment badges). Players with a confirmed seat, the host, and accepted co-GMs also have a **Discussion** tab on the live table page.