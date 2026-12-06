# User profile

The fields a person has, and the tables that hold their credentials. Behavior of sign-in, sessions, and API tokens is decided in [Password login](../adr/password-login.md). This note is the schema.

## Profile fields

A profile is the signed-in person's own record. Other people are still managed on `/users` (add, rename the display name, delete). There are no roles.

| Field | Who can change it | Shown on the profile page | Notes |
| --- | --- | --- | --- |
| `username` | The person, on their profile | Yes, editable | Login name. Unique, compared case-insensitively. 1–100 characters, no control characters. Existing rows are copied from `display_name`. |
| `display_name` | The person, on their profile. Anyone signed in can also rename it on `/users` | Yes, editable | The name on issues, comments, and the top bar. Still unique, same rules as before. |
| `first_name` | The person, on their profile | Yes, editable | Optional. Blank clears it. At most 100 characters, no control characters. |
| `last_name` | The person, on their profile | Yes, editable | Optional. Same rules as `first_name`. |
| `email` | The person, on their profile. Adding a person also collects one | Yes, editable | Required on save. Blank does not clear it. At most 254 characters, shaped like `name@example.com`, with no spaces. Unique without regard to case. Not used to sign in. A profile that already has none can still sign in and must set one on the next save. See [Email password reset](../adr/email-password-reset.md). |
| `date_of_birth` | The person, on their profile | Yes, editable | Optional calendar date. Blank clears it. It cannot be in the future. |
| Password | The person, on their profile, and only if they send the current password | Write-only | Never stored or returned. Minimum 12 characters, maximum 128. Must not match the username. A change revokes other browser sessions. |
| `created_at` | Nobody | Yes, read-only | When the row was created. |

`GET` and `PATCH /api/v1/profile` return these fields. `PATCH` still requires `display_name` and `username`. The contact fields change only when the body includes them; `null` or `""` clears a text field, and `null` clears `date_of_birth`. `GET /api/v1/users` does not include them.

These are not profile fields:

* Avatar, timezone, and biography.
* Roles or permissions. Signed-in people remain trusted equals.
* Two-factor secrets. A second factor is out of scope.
* `password_hash`, session tokens, and API token secrets.

`KEEL_DEFAULT_USER`, when set, still names the first person on an empty database and leaves the password unset. When it is unset and `KEEL_SEED_SIGN_IN` is true (the default), that first person is username `keel` with password `keel`. That password is shorter than 12 characters and matches the username; it is the only password created that way. Changing it, and every other password, still follows the rules above. A database that already has a person is not given this account. Production and the Docker image set `KEEL_SEED_SIGN_IN` false so a rebuilt empty database does not receive it. A local install still defaults to true.

## Credentials stored beside the profile

| Table | Purpose |
| --- | --- |
| `users.password_hash` | Argon2id hash. Null until `keel users set-password` or the add-user form sets one. A null hash cannot sign in. |
| `auth_sessions` | Browser sessions. The cookie holds a random token; the row holds its SHA-256 hash, an absolute expiry of 14 days, and `last_seen_at`. |
| `api_tokens` | Personal access tokens for scripts and the Cursor agent. The create response shows the secret once. The row holds a SHA-256 hash, a short prefix for the profile list, and `revoked_at`. |

## Schema

```mermaid
erDiagram
  users ||--o{ auth_sessions : "signs in with"
  users ||--o{ api_tokens : "issues"
  users {
    int id PK
    text username UK
    text display_name UK
    text password_hash "null until set"
    text email "blank until set"
    text first_name "blank until set"
    text last_name "blank until set"
    date date_of_birth "null until set"
    timestamp created_at
    timestamp updated_at
  }
  auth_sessions {
    int id PK
    int user_id FK
    text token_hash UK
    timestamp created_at
    timestamp expires_at
    timestamp last_seen_at
  }
  api_tokens {
    int id PK
    int user_id FK
    text label
    text token_prefix
    text token_hash UK
    timestamp created_at
    timestamp last_used_at
    timestamp revoked_at
  }
```

`username` is unique on `lower(username)`. `display_name` stays uniquely constrained as stored. Deleting a user still fails while an issue or comment names them. Sessions and tokens are removed with the user.

## Password recovery

A person who knows their username can request a one-hour link from the sign-in page. The link opens a page where they choose a new password and are signed in. The link is `KEEL_PUBLIC_URL` plus `/reset-password`, not the address from the request. Looking up a forgotten username emails that name to the address on the profile. Both are decided in [Email password reset](../adr/email-password-reset.md) and [Lookup username by email](../adr/lookup-username-by-email.md). Keel does not run a mail server. Those messages go out only when `KEEL_SMTP_HOST` and `KEEL_SMTP_FROM` point at a separate SMTP service, and a reset also needs `KEEL_PUBLIC_URL`, as described in the [README](../../README.md). A person receives at most one of these messages every 5 minutes.

On the server, when there is no email yet:

```bash
keel users set-password USERNAME
keel users create-token USERNAME --label "Cursor agent"
```

`set-password` prompts twice when `--password` is omitted, replaces the hash, and revokes that user's browser sessions. `create-token` prints the secret once on standard output.
