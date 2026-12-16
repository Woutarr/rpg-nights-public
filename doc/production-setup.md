# Production database setup

How to start a live instance with an empty database and a single Super Admin, then add
organisations by hand.

> **Never run `make db-seed`, `make db-fixtures` or `make db-reset` in production.**
> They load test accounts or drop the database.

## 1. Configure `.env` on the server

Copy `.env.example` to `.env` (gitignored) and set at least:

```bash
POSTGRES_USER=sl_admin
POSTGRES_PASSWORD=<long random password>
POSTGRES_DB=structura_ludis
DATABASE_URL=postgresql+asyncpg://sl_admin:<same password>@sl-db:5432/structura_ludis

DEBUG=False
SECRET_KEY=<long random string>
SUPERADMIN_MFA_REQUIRED=true
```

Generate random values with `openssl rand -base64 32`. The password in `DATABASE_URL` must match
`POSTGRES_PASSWORD`, and the database name must not end in `_test`. For email settings, see
[email-setup.md](email-setup.md).

Postgres only reads `POSTGRES_*` when it creates its data volume for the first time. To change the
password later, change it inside Postgres too (`ALTER USER ...`), not only in `.env`.

## 2. Start the stack (creates the database and tables)

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs sl-api | tail
```

`sl-db` creates the empty database. On startup, `sl-api` runs `alembic upgrade head`, which
creates every table. There is no seed data at this point.

## 3. Create the Super Admin

The email and password are only read from environment variables, so they never end up in git.
Start the line with a space to keep it out of shell history (`HISTCONTROL=ignorespace`):

```bash
 docker compose -f docker-compose.prod.yml exec -T -e SUPER_ADMIN_EMAIL='you@example.org' -e SUPER_ADMIN_PASSWORD='a-strong-password' sl-api python -m scripts.init_super_admin
```

- Optional: `-e SUPER_ADMIN_NAME='Your Name'` (default `Super Admin`).
- The account is created active and email-verified, with the privacy policy accepted.
- The script does nothing if a Super Admin already exists, and it masks the email in its output.
- On the dev stack, `make init-superadmin` does the same, reading the variables from your shell.

## 4. First login, organisation and org admin (UI)

1. Log in. Super Admin accounts must set up two-factor authentication: scan the QR code and store
   the backup codes.
2. **Admin → Organisations**: create the organisation.
3. **Admin → Members** (with the new organisation selected): add the future org admin's email with
   role **Org admin**. If they have no account yet, they get an invitation email (needs working SMTP)
   and join with that role once they set a password. The list shows **Invitation pending** until then.

The org admin can then set up venues, series and members, and share the invite link from
**Admin → Members**.

## 5. Check it

```bash
docker compose -f docker-compose.prod.yml exec sl-db psql -U sl_admin -d structura_ludis -c "SELECT email, global_role FROM users;"
```

You should see exactly one row with `SUPER_ADMIN` (plus any users you invited).

## Backups and updates

Back up the database:

```bash
docker compose -f docker-compose.prod.yml exec -T sl-db pg_dump -U sl_admin -Fc structura_ludis > backup-$(date +%F).dump
```

Restore a backup (this overwrites existing data):

```bash
docker compose -f docker-compose.prod.yml exec -T sl-db pg_restore -U sl_admin -d structura_ludis --clean --if-exists < backup-YYYY-MM-DD.dump
```

Update to a new version by pulling and running `docker compose -f docker-compose.prod.yml up -d --build`.
New migrations run automatically when `sl-api` starts, so take a backup first. Uploaded images live in
the `sl_media_data` volume: back that up too.
