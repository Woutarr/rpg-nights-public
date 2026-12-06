# Guest guide

A guest is anyone who is not signed in. You can open the home page and sign up or log in per club. **Game nights**, booking a seat, hosting a table, and the admin area need an account.

## What you can see

- The home page, including upcoming tables from **public** clubs (title, time, system, venue, and seats). Cards are a preview only; **Sign in to book** appears on them.
- Club **Sign up** and **Login** at `/{language}/{club-link}/auth/register` and `/{language}/{club-link}/auth/login`.

If you open **Game nights** while signed out, you are sent to the home page. If you open a table URL, you are sent to login (the club’s login page when the URL includes the club link).

Private clubs do not appear on the public home page.

## Create an account

Use the club’s own sign-up link when you have one. That address looks like `/{language}/{club-link}/auth/register`. Signing up there makes you a **member** of that club.

Without a club link, open **Sign up** and choose the organisation on the form.

You will be asked for:

- Email and password (at least 8 characters).
- Optional full name.
- Acceptance of the privacy policy.

After sign-up, open the verification email before you try to book a seat. Unverified accounts can sign in, but booking stays blocked. After you log in, a banner lets you resend the verification email (60-second cooldown).

## Sign in later

- **Login** on the club page, or the main login page.
- **Forgot password?** sends a reset link if that email has an account. The link expires in 1 hour.
- **Remember me** keeps you signed in on this browser.

If two-factor authentication is on for the account, you also enter a 6-digit authenticator code (or a backup code). Super admin accounts always require this.

## What you cannot do yet

- Open **Game nights** or a published table detail page (sign in first).
- Book a seat, join a waitlist, or cancel a booking.
- Suggest or edit a table.
- Open **Admin**, **My history**, **Payments**, or **Settings**.
