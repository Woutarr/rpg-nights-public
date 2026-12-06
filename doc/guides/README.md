# User guides

Structura Ludis is for tabletop RPG clubs. An organisation publishes game nights, game masters propose tables, and players book seats.

These guides describe what each role can do in the site. One person often holds more than one role: a game master is also a player, and an organisation admin can host tables.

| Guide | Who it is for |
|-------|----------------|
| [Guest](guest.md) | Someone who is not signed in |
| [Player](player.md) | A signed-in member who books seats |
| [Game master](gm.md) | Someone who proposes and hosts tables |
| [Organisation admin](organisation-admin.md) | Someone who runs one club on the platform |
| [Super admin](super-admin.md) | The platform owner |

Technical permission rules live in [`doc/roles-and-permissions.md`](../roles-and-permissions.md).

## How roles fit together

Every account has a **global role**:

- **Player** is the normal account.
- **Super admin** is the platform owner. Super admins work from **Admin**, not from **Game nights** or **My history**.

Club work uses an **organisation role** on top of that:

- **Member** can see that club, including a private one, and book like any player.
- **GM** can host tables for that club.
- **Org admin** can run the club (venues, nights, members, messaging) and can also host tables.

If you belong to more than one club, the organisation menu in the header switches which club you are looking at. The choice is remembered for **My history**, **My credits**, **Payments**, and **Admin**.

Times on game nights are shown in that organisation’s timezone.
