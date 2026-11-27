# Email setup for production

Structura Ludis sends transactional email for account verification, password reset, email address changes, booking and night notifications, GDPR flows, and messaging alerts (WhatsApp session issues and setup requests). All of these use the same backend in `app/core/email.py`.

## Local development

Docker Compose runs **Mailpit** on port **8025** (web UI). Default settings:

- `EMAIL_BACKEND=console` or `smtp` with `SMTP_HOST=sl-mail` and `SMTP_PORT=1025`
- `EMAIL_ENABLED=false` skips sending while keeping the app usable for most flows; verification still requires enabling email in production.

Use Mailpit to read verification and reset links during development.

## Production overview

You need:

1. A **domain** you control (for example `example.org`).
2. A **transactional email provider** that exposes **SMTP** credentials.
3. **DNS records** on that domain (SPF, DKIM, and ideally DMARC) so messages are not marked as spam.
4. **Environment variables** on the API service (`sl-api`).

No code changes are required when moving from Mailpit to production; only configuration.

## Recommended providers (SMTP)

Any SMTP transactional provider works. Common choices:

| Provider | Notes |
|----------|--------|
| [Brevo](https://www.brevo.com/) | Generous free tier; SMTP relay |
| [Resend](https://resend.com/) | SMTP available on paid plans; simple DNS wizard |
| [Mailgun](https://www.mailgun.com/) | SMTP + domain verification |
| [Postmark](https://postmarkapp.com/) | Strong deliverability; SMTP |

Sign up, add your sending domain, and complete their domain verification checklist before going live.

## Environment variables

Set these on `sl-api` (for example in your host `.env` or deployment secrets):

```bash
EMAIL_ENABLED=true
EMAIL_BACKEND=smtp
EMAIL_FROM_ADDRESS=noreply@yourdomain.org
EMAIL_FROM_NAME=Structura Ludis
SMTP_HOST=smtp.your-provider.com
SMTP_PORT=587
SMTP_TLS=true
SMTP_SSL=false
SMTP_USER=your-smtp-username
SMTP_PASSWORD=your-smtp-password
FRONTEND_URL=https://your-frontend-url
```

`FRONTEND_URL` is used in email links (verification, password reset, messaging setup links).

## Backends in code (what to avoid)

| `EMAIL_BACKEND` | Use in production? |
|-----------------|---------------------|
| `console` | No — logs only |
| `smtp` | **Yes** — use your provider's SMTP |
| `gmail` | No — requires interactive OAuth in a browser |
| `sendgrid` | Optional — needs API key and extra package; SMTP is enough |

## DNS (deliverability)

Your provider will show the exact records. Typically:

- **SPF** — authorizes the provider to send for your domain.
- **DKIM** — cryptographic signature on messages.
- **DMARC** — policy for failed authentication (start with `p=none`, tighten later).

Until DKIM/SPF are valid, mail may land in spam. Most providers offer a "verify domain" status in their dashboard.

## After go-live checks

1. Register a new user and confirm the verification email arrives and the link opens the frontend.
2. Request a password reset and confirm delivery.
3. Trigger a WhatsApp "needs attention" or "setup requested" event (optional) and confirm org admins receive it when `EMAIL_ENABLED=true`.

## Disabling email temporarily

Set `EMAIL_ENABLED=false`. The application will not send mail (including messaging alert emails) but registration that requires verified email will not complete until email is enabled again — plan for that if you disable it in production.