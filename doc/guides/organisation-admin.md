# Organisation admin guide

An **org admin** runs one club: its nights, rooms, members, credits, and outgoing messages. You can host tables the same way a [game master](gm.md) can, and you can book seats as a [player](player.md).

Open **Admin**. The sidebar is limited to clubs where you are an org admin. If you have several, use **Scope** at the top of the sidebar before you change anything. Pages that need a single club ask you to pick one.

You cannot create clubs, change who is a super admin, or give someone else the org admin role. Those are in the [super admin guide](super-admin.md).

## Dashboard

**Dashboard** shows counts for the club in scope: members, upcoming nights, published tables, and open seats. A banner appears when Discord, WhatsApp, or Telegram needs attention.

## Sessions

**Sessions** is the live list of tables (upcoming and past). Search by title, host, or game system. Filter by status, date range, or **Quick filter**:

- **Payments still open**
- **Published, night in progress**

Select a row for the detail panel (on a narrow screen it stacks under the list). From there you can:

- Open the public table page.
- Change status (draft, published, session completed, completed, archived, cancelled). Cancelled tables can be **restored** when the room is still free; players who were removed with the cancel come back where possible.
- **Players**: remove a confirmed player from the session.
- Cycle each confirmed player **Unpaid** → **Paid** → **No-show** (only for series where **Players pay for sessions in this series** is on). **Set table to paid** / **Set table to unpaid** on the header **Payments** page does the same for everyone at once.

When every confirmed player is paid, the session moves to **Completed** automatically (you can do this before the night ends). After the night’s end time, a session with any unpaid confirmed player moves to **Session completed** so it appears under **Payments still open**. **Save payments & close** uses the same rules.

Hosting credits are awarded separately, after the night’s end time, when credits are enabled. Unpaid sessions in **Session completed** are not auto-archived each week, so they stay visible until payments are settled.

**Download CSV** exports the filtered list.

## Payments (collectors)

Staff with **Can collect payments** (or any org admin) open **Payments** in the main header. Pick the club in the header switcher if you belong to more than one. The page opens on tonight when tables exist, otherwise the latest past night. Use **Previous night** / **Next night** or the date field. Expand a session to mark players **Unpaid**, **Paid**, or **No-show**, or **Set table to paid** / **Set table to unpaid** for everyone at once.

The **Payments** page lists only sessions from series that still collect payments.

## Logs

**Logs** in the sidebar:

- **Payment log** — who marked payments or no-shows, with search and date filters.
- **Session log** — signups, cancellations, no-shows, and status changes, plus a daily/weekly/monthly activity chart.

Pick a single club in **Scope** to load either log. Both lists can be downloaded as CSV.

## Series

A series is the repeating (or one-off) night players see under **Game nights**.

**Create series** with:

- **Frequency**: weekly, every other week, monthly, or one-off.
- Weekday, or monthly rule (same day of month, or first/second/third/fourth/last weekday).
- **Start date** (today unless you change it): no nights are scheduled before it. An every-other-week series starts on the first matching weekday from this date. A one-off series only has its date.
- **Start time** and **end time** in the club timezone.
- Optional series **minimum age** and **maximum age** (hosts can only tighten these on a table).
- **Venues for this series**: all organisation venues, or selected tables only.
- **Enable waitlist when tables are full** (maximum waitlist size is set under **Organisation settings**).
- **Dates open for players** (1–4): how many upcoming dates in that series are visible automatically.
- **Players pay for sessions in this series**.

**Edit series** opens a series' settings: dates open for players, payments, schedule and venues. The panel closes when you save the schedule or venues, or when you press **Close**. Dates are entered as dd/mm/yyyy.

**Manage dates** on an existing series:

- **Cancel date** cancels that occurrence and its published tables. Players are notified.
- **Restore date** puts back tables and seats that were cancelled with that date, where that is still possible.
- **Close** a venue, a single room, or one physical table on that date (nested under each venue).
- **Edit schedule** to change frequency, weekday, start date, or start/end time. Moving the start date later removes empty nights before it; nights that already have tables stay.

**Delete series** asks for confirmation. A series that never had a table is removed completely. Otherwise no new nights are scheduled, upcoming tables and bookings are cancelled and the people affected are emailed, and past sessions stay in history. This cannot be undone.

Dates the club has not opened yet show as **Not open yet**. On each date you can **Show to players**, **Hide from players**, or **Follow series** again after an override.

When this series uses the same venue, room, or tables at the same time as another series, you are asked to change when it runs, or to **close the shared spots** on this series or the other. Closing spots can cancel sessions already booked there.

Use **Players pay for sessions in this series** when the club tracks player payments for that night. When that option is off, **Sessions** hides payment marks, **Payments still open** ignores those tables, and the header **Payments** page skips them. After the night ends, those sessions move straight to **Completed** without waiting for payment marks.

On each date, expand a venue to close or reopen a whole venue, one room, or an individual table. Reopening the level you closed restores tables and seats cancelled at that level. Closing a venue also closes its rooms and tables for that night; you cannot close a child again until the parent is reopened.

## Venues

**Venues** is where you add the place (name and optional address), then **Add room** and **Add table**. Each physical table has a **max players** cap. Game masters pick a free physical table when they publish; they cannot exceed that cap. A table already used on that night is shown as **Taken**.

## Members

**Members** lists the club. Search by name or email, filter by role, and **Download CSV**.

- **Add member** by email as **GM (host)** or **Member**. The person needs an account with that email.
- Change a member between GM and member, or remove them. Org admins on the list cannot be demoted or removed here.
- **Can collect payments** lets a GM or member use the header **Payments** page at the club (you always have this as org admin).
- **Send password reset** emails a link that expires in 1 hour. You cannot reset a super admin’s password this way.
- **Copy invite link** copies `/{language}/{club-link}/auth/register`. People who sign up there become **members**.

You cannot assign **Org admin** from this page. Ask a super admin to do that under **Admin → Users → Manage**.

## GM credits

**GM credits** configures rewards for hosting.

- Turn credits on or off. Turning them off stops new awards. Existing balances and open requests stay usable.
- Set **Credits per session**. This amount is awarded automatically after the night’s end time. `0` awards nothing.
- **Add store** with a name and an optional link. **Archive** hides a store from new requests.
- **Hosts** shows available, reserved, and pending amounts. Search and **Download CSV**.
- **Transaction history** filters by host, amount, and date.
- **Open requests**: **Accept**, **Reject**, or **Mark completed**. The sidebar badge counts requests still waiting.

Hosts spend credits from **My credits**. See the [game master guide](gm.md).

## Organisation settings

**Organisation** in the sidebar:

- **Display name** — shown in the header and on club pages. Saving a new name also regenerates the invite **slug** (`/{language}/{slug}/…`), so existing invite links change.
- **Header icon** — square PNG, JPEG, or WebP, up to 512 KB, shown at 40×40 pixels beside the club name. Without an icon, a generated dice icon is used.
- **Waitlist size** — maximum players who can join the waitlist when a table is full (0–99). Default is 99.
- **Event timezone** — night times are stored in UTC and shown in this timezone.
- **Homepage visibility** — **Public on game nights** lists the club for guests on the home page. **Hidden from game nights** shows it only to members and super admins.

## Messaging

**Channels** connects delivery:

- **Discord**: add a webhook URL and a label, enable the digest, and **Send test message**.
- **Telegram**: create a bot with BotFather, add it to the group, then save the bot token and numeric chat id. Add labelled chats, enable the digest, and send a test.
- **WhatsApp**: read the risk notice and accept it, then link with a QR code or a pairing code from a phone that is an admin of the announcement group. Choose the group and enable the digest. Linking has to be finished by someone who has that phone. Automated WhatsApp uses an unofficial client and can put the number at risk of a ban.

**Messages** chooses what is sent. Each message type can be **daily or weekly** (weekly also picks a weekday) at a send time in the club’s timezone — except **Day-before reminder**, which only uses a send time and runs the day before each night. Types include open seats, new sessions, cancellations, available sessions (next 7 days), and the day-before lineup. Set languages and which Discord webhook, WhatsApp group, or Telegram chat receives each type.

**Admin → Messages** includes a manual copy of each digest when you need to paste it yourself.
