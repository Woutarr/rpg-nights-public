# Production bootstrap

How to start a live instance with only a Super Admin, then add organisations by hand.
Do **not** run `make db-seed` or `make db-fixtures` in production: they load test accounts.

## 1. Start the stack and run migrations

```bash
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml exec sl-api alembic upgrade head
```

Check that `DATABASE_URL` in the server `.env` points at the production database (not `..._test`).

## 2. Create the Super Admin

The email and password are read from environment variables only. They are never stored in the
repository. Either set them in the server's `.env` (gitignored) and remove them afterwards, or pass
them inline. Start the line with a space to keep it out of shell history (`HISTCONTROL=ignorespace`).

```bash
 SUPER_ADMIN_EMAIL='you@example.org' SUPER_ADMIN_PASSWORD='a-strong-password' make init-superadmin
```

`make init-superadmin` targets the default compose file. In production, run it directly:

```bash
 docker compose -f docker-compose.prod.yml exec -T -e SUPER_ADMIN_EMAIL='you@example.org' -e SUPER_ADMIN_PASSWORD='a-strong-password' sl-api python -m scripts.init_super_admin
```

Optional: `SUPER_ADMIN_NAME` (default `Super Admin`). The account is created active, email-verified and
with privacy accepted. The script does nothing if a Super Admin already exists. Its output masks the email.

## 3. Organisation and org admin (UI)

1. Log in and open **Admin → Organisations**, then create the organisation.
2. **Admin → Users**: invite the future org admin by email. This needs working SMTP; see [email-setup.md](email-setup.md).
3. **Manage** on that user: add a membership for the organisation with role **ADMIN**.

The org admin can then set up venues, series and members, and share the invite link from **Admin → Members**.
