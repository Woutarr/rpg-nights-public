# Super admin guide

A super admin owns the platform: every club, every user, and the shared game catalogue. You can also do everything in the [organisation admin](organisation-admin.md), [game master](gm.md), and [player](player.md) guides.

Sign-in requires an authenticator app. On first login, scan the QR code (or enter the key) and confirm with a 6-digit code. Store the backup codes; each code works once.

## Scope

The header organisation menu lists every club plus **All organisations**.

- **All organisations** shows game nights and admin lists across clubs. **Users** and **Organisations** stay global either way.
- Pick one club before you change that club’s venues, members, credits, or messages. The sidebar says so when a page needs a single club.

## Users

**Admin → Users** is the account list. Search by name or email, and filter by role or active status.

**Add user** sends an email invite. Set the email language. Until they accept, the row shows **Pending invite**, and **Resend invite** sends the email again. They choose a password on **Accept your invitation**.

For an existing user:

- Set the global role to **Player** or **Super Admin**. Promoting someone to super admin requires that they already have at least one organisation where they are an org admin.
- **Activate** or **Deactivate**. A deactivated person cannot log in. You cannot deactivate yourself, and you cannot deactivate another super admin.
- **Manage** sets club memberships: **Org admin**, **GM**, or **Member**. This is the only place that grants **Org admin**. Removing a membership drops that club’s access.

You cannot change your own global role from **Super Admin** to **Player**. Another super admin has to do that.

## Organisations

**Organisations** creates a club:

- **Name**, **slug** (the link code used in `/{language}/{slug}/…`), **contact email**, and **event timezone**. Night times are stored in UTC and shown in this timezone.
- **Public on game nights** lists the club for everyone. **Hidden from game nights** shows it only to members and super admins.

After the club exists, use the sidebar with that club selected to add venues, a series, and members. See the [organisation admin guide](organisation-admin.md).

## Game systems

**Game systems** is the shared catalogue hosts pick from when they suggest a table. Add or edit systems, set an image by URL or upload, and merge duplicates so old tables keep a single system.

## Messaging overview

Org admins connect Discord and WhatsApp for their own club. **Messaging overview** is the cross-club view:

- See WhatsApp and Discord status and the last digest.
- **Request setup** or **Cancel request** for WhatsApp. The org admin still completes the QR or pairing step on the phone.
- **Edit target** changes the WhatsApp group and send time.
- **Preview** shows the digest text.
- **Opt out** or **Revoke** stops a WhatsApp session.

## Activity

- **Activity log** (under the organisation group) lists admin changes for the club selected in the header.
- **Platform activity** lists global changes such as role updates, organisation changes, and authenticator resets.

## Nights across clubs

With **All organisations** selected, **Sessions** and **Session history** include every club, with an organisation filter. You can cancel and close tables in any club, using the same payment close as an org admin.

Hosting credits are still awarded per club, after that night’s end time, using the amount configured on **GM credits** for that club.
