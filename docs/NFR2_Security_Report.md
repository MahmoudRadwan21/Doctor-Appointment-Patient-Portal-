# NFR-2: Security Verification Report

## Scope

This report documents the security controls implemented across the Doctor Appointment & Patient Portal and their automated verification under **NFR-2 (Security)**.

## Implemented Security Controls

| Control Area | Implementation | Location |
|--------------|----------------|----------|
| Password Hashing | Salted Werkzeug PBKDF2/scrypt hashes (`generate_password_hash` / `check_password_hash`); zero plaintext passwords stored | `src/models/user.py` |
| Password Policy | Minimum 8-character enforcement and confirmation matching on registration, change, and reset | `src/models/user.py`, `src/controllers/auth_controller.py` |
| Progressive Lockout | Per-account lockout scaling (10s, 30s, 60s, capped at 300s) after 4+ failures; logged in `activity_logs` | `src/models/user.py`, `src/models/activity_logger.py` |
| Forced Password Change | `must_change_password` enforced globally via `@app.before_request` so temporary-password users cannot bypass `/change-password` | `src/app.py`, `src/controllers/auth_controller.py` |
| Password Reset (UC-05) | URL-safe random tokens (`secrets.token_urlsafe(32)`), stored only as 64-char SHA-256 hashes; 30-min expiry; atomic single-use (`UPDLOCK, HOLDLOCK`); anti-enumeration response; `no-referrer` & `no-store` headers | `src/models/password_reset_token.py`, `src/controllers/auth_controller.py`, `src/app.py` |
| CSRF Protection | Synchronizer token checked on `POST`/`PUT`/`PATCH`/`DELETE` via `secrets.compare_digest`; rotated on login and password change | `src/utils/csrf.py`, `src/controllers/auth_controller.py` |
| SQL Injection Prevention | Parameterized `pyodbc` queries (`?` placeholders) across all models | `src/models/*.py` |
| RBAC | `@role_required(...)` on all protected routes; guests redirect to `/login`, unauthorized roles receive HTTP `403` | `src/utils/decorators.py`, `src/controllers/*.py` |
| Session & Headers | `HttpOnly=True`, `SameSite=Lax`, `Secure=True` in production; `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; open-redirect guard on `/language` | `src/config.py`, `src/app.py`, `src/controllers/language_controller.py` |
| Container Hardening | Non-root `appuser` and Gunicorn WSGI server in `Dockerfile`; `.env` excluded via `.dockerignore` | `Dockerfile`, `.dockerignore`, `src/wsgi.py` |

## Automated Verification Suite

| Test Case / Requirement | Test File | Verified Behavior |
|-------------------------|-----------|-------------------|
| TC-03 (Password Rules) | `tests/test_auth.py` | Rejects short passwords and confirmation mismatches without creating a user |
| TC-05 (Forced Password Change) | `tests/test_security.py` | Blocks dashboard until changed, rejects wrong/reused passwords, clears flag and rotates CSRF token |
| TC-06 (Progressive Lockout) | `tests/test_auth.py` | Escalating lock durations (10s/30s/60s/300s), refuses valid password while locked, resets on success |
| TC-08 (Password Reset) | `tests/test_security.py` | SHA-256 hash-only storage, single-use, expiry & inactive rejection, generic response, HTTP E2E flow |
| TC-09 (RBAC) | `tests/test_auth.py`, `tests/test_security.py` | Cross-role matrix returns HTTP `403` across all roles; guests redirect to `/login` |
| TC-37 (CSRF & SQLi) | `tests/test_security.py` | Missing CSRF returns `400` on all auth/language POST routes; SQLi payloads fail safely |
| NFR-2 (Hashing, Cookies, Headers) | `tests/test_security.py` | Verifies PBKDF2/scrypt hashes across `users`, production cookie flags, security headers, and WSGI entry point |

## Verification Result

All security, authentication, localization, and regression tests pass with **0 failures** (`pytest -v`).
