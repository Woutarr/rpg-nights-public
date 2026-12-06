# Player guide

A player is a signed-in account. In the admin area this global role is labelled **Player**. Belonging to a club as a **member** lets you browse and book that club’s game nights. Booking works the same for every signed-in player.

If you also host games, read the [game master guide](gm.md). If you run the club, read the [organisation admin guide](organisation-admin.md).

## First time

1. Sign up with the club invite link, or choose the club on the public sign-up form. See the [guest guide](guest.md).
2. Open the verification email and confirm your address. Booking stays blocked until this is done. A banner after login (and the login page) lets you resend the email.
3. Open **Settings** (the gear in the header) and set your **birth date** if you might join age-restricted tables. The site uses it only to check minimum and maximum age. It also stores your name, language, and optional profile photo.

To join another club while signed in, use that club’s invite **Sign up** link (same path as registration). An organisation admin can also add you under **Admin → Members**.

## Find a game

Open **Game nights**.

- With one club, the list is already that club.
- With several clubs, pick the club in the header. On the public list you can also use **Choose an organiser**.
- Only dates the club has opened are listed. The club sets how many upcoming dates stay open (between 1 and 4).

Open a table for the game, language, age marks, description, venue path (venue, room, and table), the game master (and any co-GMs), and who already has a seat.

## Book a seat

On a published table that has not started, choose **Book a seat**.

You get a confirmed seat when there is room. If the table is full and the series allows a waitlist, the button is **Join waitlist**. A full waitlist, or a series with the waitlist turned off, cannot take another person.

Booking is refused when:

- Your email is not verified.
- The night has already started, or that date is outside the club’s open window.
- The table sets a minimum or maximum age and your profile has no birth date, or you are outside that range.
- You already have a confirmed seat or waitlist spot whose time overlaps this night. One person cannot hold two overlapping seats.
- You are the host of this table. Hosts do not book their own table.

A confirmation or waitlist email is sent when the booking is saved (unless you turned **Booking emails** off in Settings).

## Table discussion

With a **confirmed** seat, the table page has a **Discussion** tab. Confirmed players and hosts can post until the session is archived (then the thread is read-only). Waitlisted players do not see the thread.

You can opt in on the table for an hourly email summary of unread messages (08:00–22:00). **Settings → Privacy & Data** sets whether new tables start with that digest on.

## Change or cancel

**My history** → **Upcoming** lists seats and waitlist spots still ahead in time, marked **Confirmed** or **Waitlist**. If that series collects payments, your own **Paid** mark can appear here.

- **Cancel booking** releases a confirmed seat. The oldest waitlisted player who does not already have an overlapping seat is promoted, and both they and the game master are emailed.
- **Leave waitlist** drops a waitlist spot and does not promote anyone.

You can do the same from the table page.

## After the night

**My history** → **Played** lists nights you attended with a confirmed seat. Select a row to see the game, venue, game master, and players. Payment marks are visible only to organisation admins and the super admin. If you have hosted past sessions, **Ran as GM** appears on the same page.

## Payments (collectors)

If an organisation admin granted you **Can collect payments**, **Payments** appears in the header. Pick the club in the header if you belong to more than one. See the [organisation admin guide](organisation-admin.md) for how that page works.

## Account

**Settings** has three areas:

- **Profile** — name, birth date, language, and profile photo. If you do not upload a photo, a Gravatar based on your email is shown.
- **Security** — password, a new email address (confirmed from a link sent to the new address), and optional two-factor authentication (authenticator app and backup codes). Super admin accounts cannot turn two-factor off here.
- **Privacy & Data** — when you accepted the privacy policy, **Booking emails**, discussion digest emails by default, **Download my data**, and **Delete my account**. Deletion asks for your password, deactivates the account, and signs you out. Permanent anonymisation follows after 7 days.

The header also has the theme switch and the language switch (English or Dutch). **Logout** ends the session.

A deactivated account cannot sign in. Ask a super admin to activate it again (unless you requested deletion).
