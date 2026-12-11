# SmartGate QA & Testing Report

## 1. Automated Test Suite

Run the full suite from `smartgate/`:

```bash
.\venv\Scripts\python.exe -m pytest -v
```

### Coverage Summary
- **Authentication & Role Isolation (`tests/test_auth.py`)**: Student registration, duplicate email/register number rejection, student vs admin login isolation, `@student_required` and `@admin_required` 403 enforcement.
- **Pass Lifecycle & Validation (`tests/test_passes.py`)**: Past-date rejection, short/whitespace-only reason rejection, `expected_return_time <= leaving_time` rejection, admin notification on application, QR generated *only* after approval, idempotent 409 block on double-approve, PNG download, rejection without QR creation.
- **Security & IDOR (`tests/test_security.py`)**: Cross-student IDOR blocked on `/student/pass/<id>`, `/student/pass/<id>/download-qr`, and `/api/notifications/<id>/read`; XSS payload escaping; SQL injection resilience on search; zero-PII signed QR payload verification & tamper rejection.
- **Notifications, Gate Scanner, Return & Overdue (`tests/test_api_and_gate.py`)**: Notification polling & mark-all-read, Exit & Return gate QR verification, single-use replay prevention (`409 ALREADY_USED` / `409 ALREADY_RETURNED`), expired & future-dated token rejection, automatic overdue return alert dispatch, admin `mark-returned`, and CSV formula-injection neutralization.
- **Supabase Auth & Password Recovery (`tests/test_supabase_auth.py`)**: Student signup with email-confirmation handling, Supabase login & auto-provisioning with role isolation, admin login sync, forgot/reset password recovery flow, logout session revocation, and network timeout error handling.

---

## 2. Bugs Found & Fixed During QA Audit

| # | Area | Bug / Edge Case Found | Root Cause | Fix Applied |
|---|---|---|---|---|
| 1 | Input Validation | Submitting 10+ spaces in `reason` bypassed `Length(min=10)` and persisted an empty trimmed string. | WTForms validated raw string length before `.strip()` in the route handler. | Added `filters=[_strip]` on all text fields in `app/auth/forms.py` and `app/student/forms.py`. |
| 2 | Security (Redirect) | `approve_pass` / `reject_pass` redirected directly to `request.referrer`. | Unvalidated `Referer` header could allow an external redirect if spoofed. | Added `_safe_referrer_or_dashboard()` in `app/admin/routes.py` validating same-host scheme & netloc. |
| 3 | Responsive (`360px`) | Student registration 2-column grids and response KV grid squeezed inputs on `360px` viewports. | Fixed `grid-template-columns: 1fr 1fr` / `repeat(2, ...)` and `repeat(3, ...)` on hero metrics. | Switched to `repeat(auto-fit, minmax(...))` and mobile-first breakpoints in `student_register.html`, `landing.css`, and `response.css`. |
| 4 | Accessibility | Pressing `Escape` did not close the Admin detail drawer, reject modal, or notification dropdown. | Missing `keydown` listeners for `Escape`. | Added `Escape` key handlers in `app/static/js/admin-dashboard.js` and `app/static/js/notifications.js`. |
| 5 | Dependencies (Win) | `SQLAlchemy 2.1.10` failed to import `_immutabledict_cy` under Windows Application Control. | New Cython `.pyd` wheel binary blocked by OS policy. | Pinned `SQLAlchemy==2.0.36` in `requirements.txt`, verified clean import and execution. |

---

## 3. Manual Verification Checklist

- [x] `seed.py` creates default admin (`admin@smartgate.edu`), demo student, sample passes, and notifications.
- [x] Live Flask server boots cleanly (`http://127.0.0.1:5000`) and serves Landing, Auth, Student, Admin, Notifications, and Gate Scanner pages with `HTTP 200`.
- [x] Dark / Light theme toggle updates `data-theme` and persists in `localStorage`.
- [x] `prefers-reduced-motion` disables GSAP/Lenis/tilt/confetti animations gracefully.
- [x] All forms include CSRF tokens and client + server validation feedback.
- [x] Responsive layouts checked for `360px`, `768px`, `1024px`, and `1440px` CSS breakpoints without horizontal body overflow.
