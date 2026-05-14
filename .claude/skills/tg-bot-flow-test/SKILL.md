---
name: tg-bot-flow-test
description: End-to-end test checklist for the bot — onboarding, video_note upload, generation, payment, delivery, error recovery. Use before each release or after touching critical handler flows.
---

# Telegram Bot Flow Test

Manual + scripted E2E test plan for the bot. Run before any release that touches user-facing flows.

## When to use
- Pre-release regression check
- After major changes to FSM, payment flow, or image-gen integration
- Smoke test after deployment to staging

## Setup
- Test bot token (separate from prod), pointing at staging backend
- Test Telegram account (or use real account in a dedicated test chat)
- Sandbox payment provider credentials (Stars test mode, YooKassa test merchant)
- Mock or staging image-gen endpoint (don't burn real $$ on smoke tests)

## Test matrix

### 1. Onboarding
- [ ] `/start` → welcome message, language selection works
- [ ] Consent flow: cannot proceed without explicit consent for face processing
- [ ] Consent declined → bot exits gracefully with explanation
- [ ] `/start` after onboarding → goes to main menu, doesn't re-onboard

### 2. Reference upload
- [ ] Single photo → accepted, preview shown, "add more / proceed" choice
- [ ] Video_note (round clip) → accepted, frame extraction shown
- [ ] Photo > size limit → rejected with friendly message
- [ ] Video_note > 60s → rejected with friendly message
- [ ] Non-image file (sticker, document) → rejected
- [ ] NSFW reference (test with explicit sample) → rejected, no upload to S3
- [ ] Multiple photos → all stored, count displayed
- [ ] `/cancel` mid-upload → state cleared, can restart

### 3. Generation flow
- [ ] User picks scene/style → confirmation screen with credit cost
- [ ] Insufficient credits → routed to purchase, NOT to generation
- [ ] Generation submitted → "in progress" message with ETA
- [ ] Generation completes → results delivered with regenerate / variants buttons
- [ ] Generation fails (provider error) → user notified, credits refunded, error logged
- [ ] User dismisses bot mid-generation → result still delivered when ready

### 4. Payments (Stars)
- [ ] Buy credits / subscription → invoice shown
- [ ] `pre_checkout_query` accepted, payment confirmed → credits/sub granted
- [ ] Duplicate `successful_payment` (replay test) → no double-credit (idempotency)
- [ ] Refund initiated from admin → credits revoked, user notified
- [ ] Subscription auto-renewal webhook → period extended, no user action needed
- [ ] Subscription expired → user gracefully degraded, prompted to renew

### 5. Profile copywriting
- [ ] Request bio → 3 variants produced with different registers
- [ ] User picks variant → saved, reusable
- [ ] Regenerate request → new variants, doesn't repeat exact prior outputs

### 6. Edge cases
- [ ] Bot restart mid-flow → user state recoverable (Redis FSM)
- [ ] User blocks bot → graceful failure on next outbound, no crash loop
- [ ] User in middle of payment, network drops → completes on reconnect, no double-charge
- [ ] Concurrent generations from same user → queued, not parallelized (cost control)

### 7. Right to erasure
- [ ] `/delete_my_data` (or settings menu) → confirmation prompt
- [ ] Confirm → all uploads, generations, derived data deleted within stated SLA
- [ ] Verify in S3 + DB that data is actually gone (not just soft-flagged)

## Exit criteria
- All items checked or explicitly waived (with reason logged)
- Sentry shows no new errors during test run
- Payment ledger reconciles to test transactions

## Anti-patterns
- Skipping idempotency tests because "it worked once"
- Testing only happy paths
- Manual-only — automate the boring 80% (FSM transitions, basic uploads), keep manual for UX feel and visual checks
