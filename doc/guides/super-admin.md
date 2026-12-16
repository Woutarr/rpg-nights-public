# Super admin guide

A super admin owns the platform: every club, every user, and the shared game catalogue. You can also do everything in the [organisation admin](organisation-admin.md) guide for any club.

You do **not** use the player **Game nights**, **My history**, or **My credits** links. Those stay hidden; opening `/my/history` or `/my/credits` sends you to **Admin**. Host and manage tables from **Admin → Sessions**. Hosting credits for a club are configured on **Admin → GM credits**.

Sign-in requires an authenticator app. On first login, scan the QR code (or enter the key) and confirm with a 6-digit code. Store the backup codes; each code works once. In **Settings → Security**, two-factor authentication cannot be turned off for this account.

## Scope

The header organisation menu lists every club plus **All organisations**.

- **All organisations** shows admin lists across clubs. **Users**, **Organisations**, **Game systems**, and **Messaging overview** stay global either way.
- Pick one club before you change that club’s venues, members, credits, or messages. The sidebar says so when a page needs a single club.

## Dashboard

**Dashboard** shows club counts when one organisation is in scope, plus platform totals (users and super admins). A banner appears when any club’s Discord, WhatsApp, or Telegram needs attention.

## Users

**Admin → Users** is the account list. Search by name or email, and filter by role, organisation, or active status. **Download CSV** exports the list.

**Add user** sends an email invite. Set the email language. Until they accept, the row shows **Pending invite**, and **Resend invite** sends the email again. They choose a password on **Accept your invitation**.

For an existing user:

- Set the global role to **Player** or **Super Admin**. Promoting someone to super admin requires that they already have at least one organisation where they are an org admin.
- **Activate** or **Deactivate**. A deactivated person cannot log in. You cannot deactivate yourself, and you cannot deactivate another super admin.
- **Send password reset** emails a link that expires in 1 hour (activated users only; pending invites use **Resend invite**).
- **Manage** sets club memberships: **Org admin**, **GM**, or **Member**. This is the only place that grants **Org admin**. Removing a membership drops that club’s access.

You cannot change your own global role from **Super Admin** to **Player**. Another super admin has to do that.

## Organisations

**Organisations** creates a club:

- **Name**, **slug** (the link code used in `/{language}/{slug}/…`), **contact email**, and **event timezone**. Night times are stored in UTC and shown in this timezone.
- **Public on game nights** lists the club for everyone. **Hidden from game nights** shows it only to members and super admins.

After the club exists, org admins (and you) can rename it, change timezone, icon, and homepage visibility under **Admin → Organisation**. Renaming regenerates the slug. Use the sidebar with that club selected to add venues, a series, and members. See the [organisation admin guide](organisation-admin.md).

### Archiving and deleting a club

**Archive** hides a club from everyone except super admins: public pages, invite links, game nights, the organisation menu, club admin, and members' bookings and history. Nobody can join, host, or book, and the club's messages stop. **Players with upcoming bookings are not emailed**, so tell them yourself.

Turn on **Show archived** to see archived clubs. **Restore** brings a club back with all its data.

**Delete permanently** unlocks 90 days after archiving and asks you to type the club's slug. It removes venues, series, sessions, bookings, GM credits, and messaging setup, and cannot be undone. User accounts and audit logs are kept. Export any payment records the club needs before deleting. Archiving a restored club again restarts the 90 days, and the slug stays reserved until deletion.

## Game systems

**Game systems** is the shared catalogue hosts pick from when they host a session. New names that hosts type when publishing appear here.

- Search, sort, and **Download CSV**.
- Set an image by URL or upload; remove or replace it.
- Filter **Has image suggestions**. When a host suggested a default image for a system that had none, **Accept as default** or **Dismiss**.
- Merge duplicates so old tables keep a single system (source into target).

## Messaging overview

Org admins connect Discord, Telegram, and WhatsApp for their own club. **Messaging overview** is the cross-club view:

- See WhatsApp and Discord status and the last digest.
- **Request setup** or **Cancel request** for WhatsApp. The org admin still completes the QR or pairing step on the phone.
- **Edit target** changes the WhatsApp group and send time.
- **Preview** shows the digest text.
- **Opt out** or **Revoke** stops a WhatsApp session.

## Logs

Under **Logs**:

- **Payment log** and **Session log** — same as an org admin, for the club in **Scope**.
- **Email log** — outbound messages the mail server accepted or rejected (metadata only). Delivery and bounces live in your SMTP provider.
- **Activity log** — admin changes for the club selected in **Scope**.
- **Platform activity** — global changes such as role updates, organisation changes, and authenticator resets.

## Nights across clubs

With **All organisations** selected, **Sessions** includes every club, with an organisation filter. You can cancel, restore, change status, and close tables in any club, using the same payment and no-show marks as an org admin.

Hosting credits are still awarded per club, after that night’s end time, using the amount configured on **GM credits** for that club.
