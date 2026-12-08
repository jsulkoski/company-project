# Nexova FastAPI backend

This backend currently implements stateless JWT authentication and stores authentication data in TinyDB. User and profile records are **not** stored in SQL/PostgreSQL. Future business/inventory records should reference the TinyDB user ID as `user_uuid`.

## Setup

```bash
cd services/api
# Configure SECRET_KEY in services/api/.env or the repository-root .env
uv sync
uv run uvicorn api.main:app --reload
```

Keep `.env` out of source control. `SECRET_KEY` and `ACCESS_TOKEN_EXPIRE_MINUTES` configure JWT signing and expiry. `DATABASE_PATH` selects the local TinyDB JSON file; do not use the same file for business data. `RESEND_API_KEY` configures application email delivery; optionally set `RESEND_FROM_EMAIL` and `RESEND_TO_EMAIL`. The app checks `services/api/.env` and then the repository-root `.env`; environment variables override both. Do not use session or cookie authentication.

The public `POST /applications` endpoint sends the applicant's form fields and CV attachment to the configured recruiting inbox. The Resend key stays on the API server. The default sender `onboarding@resend.dev` is for testing; verify a sending domain and configure `RESEND_FROM_EMAIL` before production. The static website calls `http://127.0.0.1:8000` by default; set `window.NEXOVA_API_URL` before `js/validation.js` to change the backend URL.

Open `http://127.0.0.1:8000/docs` to explore the API. Register with `POST /users`, authorize via the `OAuth2PasswordBearer` button using the user's email and password, then call protected routes. OAuth2's password flow sends the email as the form `username` field to `POST /auth/login`.

## Routes

- `POST /users` — register (role always defaults to `user`); accepts optional name, phone, and address for the linked profile.
- `GET /users`, `GET /users/{user_id}` — authenticated user listing and self lookup; a user may look up another user only as an admin.
- `PUT /users/{user_id}` — update own email/password; role changes require admin. Admins can update other users.
- `DELETE /users/{user_id}` — users may delete their own account; only admins may delete another user. Deletion also removes the linked profile.
- `POST /auth/login` — validate credentials and return a signed JWT.
- `POST /auth/forgot-password`, `POST /auth/reset-password` — email a 30-minute, single-use reset link and complete the reset.
- `POST /auth/change-password` — authenticated password change; requires the current password.
- `GET /auth/me` — authenticated email, role, and linked profile.
- `GET /profiles/me`, `PUT /profiles/me` — authenticated user's profile.
- `GET /health`, `GET /system/status`, `GET /system/identity` — protected system endpoints.
- `GET /profiles/me`, `PUT /profiles/me`, user-management routes other than `POST /users`, and `/auth/me` and `/auth/change-password` — protected by the same JWT dependency. Protected routers apply authentication at router level so new endpoints added to those routers are protected by default.

The current `services/api` source does not define supplier or incident routes. When those business routers are added, put `Depends(get_current_user)` on the router itself (or on each route) so they require the same bearer token. Public entry points such as `POST /users`, login/password-recovery routes, and `POST /applications` remain unauthenticated by design.

Passwords are bcrypt hashes using `from passlib.hash import bcrypt` from the requested libpass compatibility package; plain-text passwords are never persisted or returned.

### Password recovery safeguards

`POST /auth/forgot-password` uses the same generic response for registered, unknown, and rate-limited addresses. Requests are limited to **3 per normalized email address per rolling hour**. The limiter stores only an HMAC of the normalized email and request timestamps in the `password_reset_requests` TinyDB table, and its state persists across application restarts. The reset audit trail is stored in `password_reset_audit`; each valid reset attempt is recorded with a UTC timestamp, the outcome (`succeeded` or `rejected`), and the request's direct client IP (`Request.client.host`). Forwarded-IP headers are not trusted by this endpoint.

Password reset delivery uses the repository-root `.env` variables `RESEND_API_KEY`, `RESEND_FROM_EMAIL` (defaults to `onboarding@resend.dev`), and `RESET_PASSWORD_URL` (defaults to `http://127.0.0.1:8080/reset-password/`). `RESEND_TO_EMAIL` is used for recruiting application mail and does not affect password reset delivery, which goes to the account's email. The generic forgot-password response is returned even when email delivery is unconfigured or fails. Configure a verified Resend sender domain and a public HTTPS `RESET_PASSWORD_URL` for deployment.

## Tests

```bash
uv run pytest
```

Tests use an isolated temporary TinyDB file. Before deployment, configure a high-entropy secret and persist/backup the TinyDB auth file securely. TinyDB is suitable for this project scaffold but is not a substitute for a transactional database at high concurrency or multi-process scale.
