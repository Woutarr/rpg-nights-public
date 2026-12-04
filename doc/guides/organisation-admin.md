# Organisation admin guide

An **org admin** runs one club: its nights, rooms, members, credits, and outgoing messages. You can host tables the same way a [game master](gm.md) can, and you can book seats as a [player](player.md).

Open **Admin**. The sidebar is limited to clubs where you are an org admin. If you have several, use **Scope** at the top of the sidebar before you change anything. Pages that need a single club ask you to pick one.

You cannot create clubs, change who is a super admin, or give someone else the org admin role. Those are in the [super admin guide](super-admin.md).

## Dashboard

**Dashboard** shows counts for the club in scope, such as upcoming nights, open seats, and published tables.

## Sessions

**Sessions** is the live list of tables.

- Search by title, host, or game system.
- Filter by status, or by **Attention**: unpaid, published after the night has started, or cancelled.
- **Open** goes to the table.
- **Cancel** cancels a table in your club. Players lose their seats.
- **Players** removes a confirmed player from the session.
- Payment checkboxes record who has paid (only for series where **Players pay for sessions in this series** is on). When every confirmed player is paid, the session moves to **Completed** automatically (you can do this before the night ends). After the night’s end time, a session with any unpaid confirmed player moves to **Session completed** so it appears under **Attention → unpaid**. **Save payments & close** uses the same rules.
- Hosting credits are awarded separately, after the night’s end time, when credits are enabled. Unpaid sessions in **Session completed** are not auto-archived each week, so they stay visible until payments are settled.

## Payments (collectors)

Staff with **Can collect payments** (or any org admin) open **Payments** in the main header. Pick the club in the header switcher if you belong to more than one. The page opens on tonight when tables exist, otherwise the latest past night. Use **Previous night** / **Next night** or the date field. Expand a session to mark players paid or **Set table to paid** for everyone at once.

## Session history

**Session history** is a read-only grid of past tables (the night has ended, and the table and date were not cancelled). Filter by title, GM, system, and dates. The detail panel includes payment marks for players. On a narrow screen the detail stacks under the list.

## Series

A series is the repeating (or one-off) night players see under **Game nights**.

**Create series** with:

- **Frequency**: weekly, every other week, monthly, or one-off.
- **Anchor date**, weekday, or monthly rule (same day of month, or first/second/third/fourth/last weekday).
- **Enable waitlist when tables are full**, and an optional **maximum waitlist spots**.

**Manage dates** on an existing series:

- **Cancel date** cancels that occurrence and its published tables. Players are notified.
- **Restore date** puts back tables and seats that were cancelled with that date, where that is still possible.
- **Close** a venue, a single room, or one physical table on that date (nested under each venue).

Dates the club has not opened yet show as **Not open yet**. On each date you can **Show to players**, **Hide from players**, or **Follow series** again after an override.

Each series has **Dates open for players** (1–4): how many upcoming dates in that series are visible automatically. You set this when you create the series or save it on the series row.

Use **Players pay for sessions in this series** when the club does not track player payments for that night (for example a free evening). When that option is off, **Sessions** hides payment marks, **Attention → unpaid** ignores those tables, and the header **Payments** page lists only sessions from series that still collect payments. After the night ends, those sessions move straight to **Completed** without waiting for payment marks.

On each date, expand a venue to close or reopen a whole venue, one room, or an individual table. Reopening the level you closed restores tables and seats cancelled at that level. Closing a venue also closes its rooms and tables for that night; you cannot close a child again until the parent is reopened.

## Venues

**Venues** is where you add the place, then **Add room** and **Add table**. Game masters pick a free physical table when they publish. A table already used on that night is shown as **Taken**.

## Members

**Members** lists the club.

- **Add member** by email as **GM (host)** or **Member**. The person needs an account with that email.
- Change a member between GM and member, or remove them.
- **Can collect payments** lets a GM or member use the header **Payments** page at the club (you always have this as org admin).
- **Copy invite link** copies `/{language}/{club-link}/auth/register`. People who sign up there become **members**.

You cannot assign **Org admin** from this page. Ask a super admin to do that under **Admin → Users → Manage**.

## GM credits

**GM credits** configures rewards for hosting.

- Turn credits on or off. Turning them off stops new awards. Existing balances and open requests stay usable.
- Set **Credits per session**. This amount is awarded automatically after the night’s end time. `0` awards nothing.
- **Add store** with a name and an optional link. **Archive** hides a store from new requests.
- **Hosts** shows available, reserved, and pending amounts.
- **Open requests**: **Accept**, **Reject**, or **Mark completed**. The sidebar badge counts requests still waiting.

Hosts spend credits from **My credits**. See the [game master guide](gm.md).

## Organisation settings

**Organisation** in the sidebar:

- Upload, replace, or remove the header icon (square PNG, JPEG, or WebP, up to 512 KB). It is shown at 40×40 pixels beside the club name.

## Messaging

**Channels** connects delivery:

- **Discord**: add a webhook URL and a label, enable the digest, and **Send test message**.
- **WhatsApp**: read the risk notice and accept it, then link with a QR code or a pairing code from a phone that is an admin of the announcement group. Choose the group and enable the digest. Linking has to be finished by someone who has that phone. Automated WhatsApp uses an unofficial client and can put the number at risk of a ban.

**Messages** chooses what is sent. Each message type can be **daily or weekly** (weekly also picks a weekday) at a send time in the club’s timezone — except **Day-before reminder**, which only uses a send time and runs the day before each night. Types include open seats, new sessions, cancellations, available sessions (next 7 days), and the day-before lineup. Set languages and which Discord webhook, WhatsApp group, or Telegram chat receives each type.

**Admin → Messages** includes a manual copy of each digest when you need to paste it yourself.
