# Security

## Reporting a problem

Please **do not** open a public issue for a security problem. Use GitHub's
**Security → Report a vulnerability** button on this repository instead, and include how to reproduce it.

## What matters most here

- A person must only ever be able to read or change **their own** movies (see `supabase/schema.sql`).
- No secret (API key, bot token, signing key, `service_role` key) may ever be committed.

If you find a secret in this repository's history, report it the same way so it can be revoked.
