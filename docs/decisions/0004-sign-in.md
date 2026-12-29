# 0004: Sign-in for the CEO account

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- **One account.** It is created from the command line, never through the web. A unique index in the database (`users_single_account`) refuses a second account.
- **Sign-in** needs email, password and a 6-digit authenticator code, in one request. Every failure gets the same answer ("Email, password or code is incorrect."). The audit log records the real reason.
- **Password:** at least 12 characters, hashed with argon2id. Hashes are upgraded automatically when the settings change.
- **Authenticator (TOTP):** the setup only saves once the CEO enters a working code. The secret is encrypted at rest with `TOTP_ENCRYPTION_KEY` (Fernet). A code works once; the last accepted time step is stored. One step of clock drift is allowed either way.
- **Lockout:** 5 failures in a row lock the account for 15 minutes.
- **Sessions are server-side.** The cookie `ziva_session` holds a random token, and the database stores only its SHA-256 hash. The cookie is `HttpOnly` and `SameSite=Strict`, and `Secure` outside local development. A session ends after 2 hours idle, or 12 hours at most. Signing out revokes it in the database.
- **Cross-site protection:** every changing API request (POST, PUT, PATCH, DELETE) must carry an `Origin` listed in `ALLOWED_ORIGINS`.
- **Audit entries:** `auth.ceo_created`, `auth.login_succeeded`, `auth.login_failed` (with reason and IP), `auth.account_locked`, `auth.logout`.

## Why

- Server-side sessions can be revoked at once, and the token never reveals anything. A signed JWT can do neither.
- A single sign-in request keeps the flow simple for one user. Because a failure never says which detail was wrong, nothing leaks.

## Limits and follow-ups

- The IP recorded is the one the backend sees. Behind the Next.js proxy, that is the frontend container. Real client IPs need a trusted proxy header in production.
- There is no self-service reset for a lost phone or password. For now, recovery is: stop the app, delete the user row with database access, and run `create-ceo` again. A proper recovery flow belongs to a later milestone.
- Lockout is per account. With one account, this also limits guessing.
