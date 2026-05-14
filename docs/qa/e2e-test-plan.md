# E2E Test Plan — AI Dating Profile Booster

**Version:** 1.0  
**Date:** 2026-05-14  
**Scope:** Manual QA on a real staging Telegram bot against a staging backend.  
**Owner:** QA / qa-test-engineer  

---

## Pre-Conditions

| Item | Required value |
|---|---|
| Telegram bot | Separate staging bot token (never prod) |
| Test Telegram account | Dedicated account — not a personal one |
| Backend URL | https://staging.api.datingbooster.example.com |
| Stars payment | Telegram test-mode Stars (sandbox) — real XTR not spent |
| Image-gen | Stub mode (`FAL_API_KEY=""`) or staging mock endpoint |
| Sentry | Staging DSN connected, errors visible in real time |
| Grafana | Staging dashboard accessible |
| DB access | Read-only psql access to staging Postgres |
| S3 access | Read access to staging MinIO/S3 |

---

## Scenario Matrix

### S-01 First-time onboarding (happy path)

**Pre-condition:** Test account has never used the bot.  
**Steps:**  
1. Send `/start` to bot.  
2. Observe welcome message with consent inline button.  
3. Tap "Согласен на обработку биометрии".  
4. Observe acknowledgement message.  

**Expected result:**  
- User row created in `users` table with `consent_biometric_at` populated.  
- `user_quota` row created with `generations_balance = 0`.  
- FSM state is `AwaitingFace`.  

---

### S-02 Repeat /start after consent

**Pre-condition:** S-01 completed.  
**Steps:**  
1. Send `/start`.  

**Expected result:**  
- Bot sends "consent_already_given" message (no consent keyboard).  
- FSM state remains `AwaitingFace`.  
- No duplicate user row inserted.  

---

### S-03 Photo upload (happy path)

**Pre-condition:** FSM state = `AwaitingFace`, user has consent.  
**Steps:**  
1. Send a valid JPEG photo (< 20 MB).  

**Expected result:**  
- Bot replies "processing".  
- `face_uploads` row created in DB, `deleted_at` is NULL.  
- S3 object appears in `uploads` bucket under `faces/`.  
- `expires_at` = received time + 1 hour.  
- FSM state transitions to `AwaitingArchetype`.  
- Archetype keyboard displayed.  

---

### S-04 Video note upload (happy path)

**Pre-condition:** FSM state = `AwaitingFace`, user has consent.  
**Steps:**  
1. Send a round video clip (5–60 seconds, < 20 MB).  

**Expected result:** Same as S-03 but `source = video_note` in DB.  

---

### S-05 Full generation flow end-to-end

**Pre-condition:** User has consent, balance ≥ 1, face upload done (AwaitingArchetype).  
**Steps:**  
1. Tap any archetype button (e.g. "Студент").  
2. Answer age (e.g. "27").  
3. Answer profession (e.g. "Инженер").  
4. Answer facts (e.g. "Люблю горы").  
5. Tap tone button ("Серьёзный").  

**Expected result:**  
- Backend creates `generation_jobs` row with `status = queued`.  
- `user_quota.generations_balance` decremented by 1.  
- Bot sends "generation started" message.  
- After worker completes (stub: ~2 seconds): bot sends media group (≥ 1 image) + bio text.  
- `generation_jobs.status = succeeded`.  
- Face upload S3 object deleted; `face_uploads.deleted_at` populated.  
- FSM state = `Done`.  

---

### S-06 Purchase Telegram Stars — standard package

**Pre-condition:** Test account in Telegram Stars sandbox.  
**Steps:**  
1. Send `/buy`.  
2. Tap "5 генераций (200 ⭐)" button.  
3. Confirm payment in Telegram UI.  

**Expected result:**  
- `payments` row inserted with `status = confirmed`, `amount_stars = 200`, `package_id = standard`.  
- `user_quota.generations_balance` incremented by 5.  
- Bot sends success message with new balance.  

---

### S-07 Payment idempotency (replay test)

**Pre-condition:** Obtain `telegram_payment_charge_id` from a confirmed test payment.  
**Steps:**  
1. Call `POST /v1/payments/record` twice with identical payload including the same `telegram_payment_charge_id`.  

**Expected result:**  
- Second call returns HTTP 200.  
- `payment_id` in both responses is identical.  
- `user_quota.generations_balance` incremented only once.  
- Single row in `payments` table for that `charge_id`.  

---

### S-08 Admin login and stats

**Pre-condition:** Admin user row exists in `admin_users`.  
**Steps:**  
1. `POST /admin/auth/login` with correct credentials.  
2. Use returned JWT to call `GET /admin/stats`.  

**Expected result:**  
- Login returns 200 with `access_token`.  
- Stats endpoint returns 200 with all required fields non-null.  
- `admin_users.last_login_at` updated.  

---

### S-09 Admin refund flow

**Pre-condition:** A confirmed payment exists (S-06 completed).  
**Steps:**  
1. Login as admin (S-08).  
2. `POST /v1/payments/refund/{payment_id}` with admin JWT.  
3. Verify response.  

**Expected result:**  
- Response 200, `status = refunded`.  
- `user_quota.generations_balance` decremented by granted credits (floor 0).  
- `payments` row has `status = refunded`.  
- A second refund attempt returns 409.  

---

### S-10 /cancel mid-flow

**Pre-condition:** FSM in any non-Done state.  
**Steps:**  
1. Send `/cancel`.  

**Expected result:**  
- Bot confirms cancellation.  
- FSM state cleared.  
- Subsequent `/start` shows welcome + consent keyboard.  

---

## Negative Scenarios

### N-01 Upload without consent

**Steps:** Attempt to send a photo without tapping consent first.  
**Expected:** Bot replies with consent-required message; no upload to S3; no `face_uploads` row.

---

### N-02 File too large

**Steps:** Send a file > 20 MB (use `curl` or `Bot API sendDocument` with large file).  
**Expected:** Bot replies "too large"; HTTP 413 from upload endpoint; no S3 object created.

---

### N-03 Wrong file format (non-image)

**Steps:** Send a PDF or text document.  
**Expected:** Bot ignores or replies with unsupported-format message. HTTP 415 from upload endpoint.

---

### N-04 Insufficient credits

**Steps:** Reach `trigger_generation` with `generations_balance = 0`.  
**Expected:** HTTP 402 from backend; bot sends "no credits" message; no `generation_jobs` row created.

---

### N-05 Amount mismatch in payment

**Steps:** Call `POST /v1/payments/record` with `amount_stars` that does not match the package.  
**Expected:** HTTP 422; balance not changed; no payment row created.

---

### N-06 Expired admin token

**Steps:** Use a JWT with `exp` in the past.  
**Expected:** HTTP 401 on any `/admin/*` endpoint.

---

### N-07 Network error simulation (backend unreachable)

**Steps:** Temporarily disable the backend service; trigger a bot action that calls backend.  
**Expected:** Bot retries 3 times then sends a generic error message. No crash; Sentry logs error event.

---

### N-08 Bot restart mid-FSM

**Steps:** Start a flow (AwaitingBioProfession state), restart the bot process.  
**Expected:** After restart, user can resume from current FSM state (Redis-backed storage persists state).

---

## Pre-Release Checklist

Run before every production deploy. Sign off each item.

| # | Check | Owner | Status |
|---|---|---|---|
| 1 | Unit tests pass: `pytest -m "not integration"` | CI | |
| 2 | Integration tests pass: `pytest -m integration` | CI | |
| 3 | Docker build succeeds: `docker compose build` | CI | |
| 4 | Alembic migrations apply cleanly to staging DB | DevOps | |
| 5 | S-01 onboarding on staging bot | QA | |
| 6 | S-03 photo upload on staging bot | QA | |
| 7 | S-05 full generation flow on staging bot | QA | |
| 8 | S-06 Stars payment in sandbox mode | QA | |
| 9 | S-07 idempotency replay test | QA | |
| 10 | S-08 admin login + stats | QA | |
| 11 | N-01 no-consent upload rejected | QA | |
| 12 | N-04 zero-credit generation rejected | QA | |
| 13 | Sentry: no new unresolved errors after smoke run | QA | |
| 14 | Grafana: error rate < 1% on staging | QA | |
| 15 | `.env.example` up to date | Dev | |

---

## Sentry / Grafana Monitoring After Release

### Sentry alerts to watch (first 30 minutes post-deploy)

| Event | Threshold | Action |
|---|---|---|
| `BackendError 5xx` | > 5 per minute | Rollback candidate |
| `generate_images_task.provider_error` | > 3 per minute | Check image-gen stub/provider |
| `payment_record_race_idempotent` | > 10 per minute | Possible payment replay attack |
| Unhandled exception in any handler | Any | Immediate investigation |

### Grafana panels

| Panel | Healthy baseline |
|---|---|
| HTTP 5xx rate (backend) | < 0.5% |
| Generation job success rate | > 95% |
| Median generation latency | < 30 s (stub) |
| `user_quota` average balance | Positive trend post-payment |
| Redis pubsub delivery lag | < 2 s |
| S3 upload error rate | 0% |
