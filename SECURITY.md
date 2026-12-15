# Security

How the Device Safety Watchdog secures access and traffic.

## 1. Authentication — JWT tokens
- On login, the API issues a **signed JWT** (`api.py` → `create_token`) containing
  the user's email, role, and an expiry (default 12 h, `JWT_EXP_MINUTES`).
- A middleware verifies the token on **every** request; no valid token → **401**.
  Only `/health`, `/docs`, and `/auth/*` are public.
- The React client stores the token and sends it as `Authorization: Bearer <token>`
  on every request; on 401 it redirects to the login page.
- The signing secret is `JWT_SECRET` in `.env` — **set a long random value in
  production**: `python -c "import secrets;print(secrets.token_hex(32))"`.

## 2. Password hashing — bcrypt
- Passwords are hashed with **bcrypt** (salted, deliberately slow) in `src/db.py`.
- Legacy SHA-256 hashes still verify and are **auto-upgraded to bcrypt** on the
  next successful login (seamless migration).

## 3. Encrypted traffic — HTTPS

**Local testing (self-signed):**
```bash
python scripts/make_cert.py       # writes certs/cert.pem + certs/key.pem
uvicorn api:app --port 8443 --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
# -> https://localhost:8443  (browser warns about the self-signed cert; that's expected)
```

**Production (automatic real certificates) — recommended:**
Use the included **`Caddyfile`**. Caddy fetches and renews real Let's Encrypt
certificates automatically and serves the app over HTTPS:
```bash
cd frontend && npm run build      # build the React app -> frontend/dist
uvicorn api:app --port 8000       # backend
caddy run --config Caddyfile      # HTTPS on your domain (edit "your-domain.com")
```

## Still to add for full production hardening
- Rate limiting on `/auth/login` (brute-force protection)
- Refresh tokens / token revocation
- Secrets in a managed store (not `.env`) for cloud deployments
