# SmartGate — QR-Based Digital Gate Pass & Exit Management System

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy-003B57?style=flat-square&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-10B981?style=flat-square)

SmartGate replaces paper college gate slips with a secure, role-isolated digital pass workflow. Students apply online, wardens review and approve with remarks, and approved requests mint a **tamper-proof, date-scoped QR code** (`itsdangerous` + UUID) containing zero raw personal data.

---

## Key Features

- **Role-Isolated Auth & Supabase Integration**: Separate Student Login, Student Registration, Admin Console Login, and Forgot/Reset Password flows powered by **Supabase Auth** (GoTrue REST) when `SUPABASE_URL` & `SUPABASE_ANON_KEY` are configured, with automatic local SQLite fallback for offline development, plus `Flask-Login`, CSRF tokens, and `Flask-Limiter` rate limits.
- **Validated Gate Pass Applications**: Client-side + server-side validation for required fields, length limits, leaving date bounds (no past dates), and planned **Out-Time / Expected Return Time** windows.
- **Overdue Return Tracking & Alerts**: Automatic detection of students who exited campus and missed their expected return time, triggering in-app alerts for both admins and students plus a one-click **Mark Returned** workflow and **Overdue** filter.
- **Admin Console & Slide-Over Inspection**: Live KPI stat cards (including live overdue count), search & multi-filter table (status, department, date, overdue), slide-over pass detail drawer, reject confirmation modal, CSV export, and security audit log.
- **Cryptographic QR Minting (Approval-Only)**: QR codes are generated *only* after admin approval, encode only a signed token (`pid`, `jti`, `vdate`), and expire automatically after the leaving date.
- **Dedicated Response & Pass Page**: Displays status (`Pending` / `Approved` / `Rejected`), out/return window, return status, admin remarks, scan-line animated QR reveal, one-click PNG download, and print-friendly layout.
- **Real-Time In-App Notifications**: Bell badge with 10-second polling, toast alerts, unread counter, and dedicated notifications view.
- **Dual-Mode Gate QR Scanner (Bonus)**: Camera-powered (`/gate/scan` via `html5-qrcode`) and manual token verifier supporting **Exit Gate (Check-Out)** and **Return Gate (Check-In)** modes with duplicate-scan prevention.
- **Responsive Glass UI & Theme Toggle**: Dark/light theme toggle persisted in `localStorage`, GSAP staggered reveals, Lenis smooth scroll, and `prefers-reduced-motion` support across `360px`–`1440px`.

---

## Workflow Architecture

```mermaid
flowchart LR
    S[Student Registers / Logs In] --> A[Submits Gate Pass Form]
    A --> DB[(SQLite: Status = Pending)]
    DB --> NA[In-App Alert to Admin]
    NA --> AD{Admin Reviews Request}
    AD -- Reject + Remark --> RJ[(Status = Rejected, No QR)]
    AD -- Approve + Remark --> TK[Mint Signed UUID+HMAC Token]
    TK --> QR[Generate QR PNG]
    QR --> NS[In-App Alert to Student]
    NS --> RP[Student Response Page + Download QR]
    RP --> GS[Gate Scanner /api/gate/verify]
    GS -- Valid Date & Unused --> USED[Mark USED & Log Exit]
```

---

## Project Structure

```text
smartgate/
├── app/
│   ├── __init__.py          # App factory, security headers, error handlers
│   ├── extensions.py        # SQLAlchemy, LoginManager, CSRF, Limiter
│   ├── models.py            # User, GatePass, Notification, ActivityLog
│   ├── main/                # Landing page, notifications view, gate scanner
│   ├── auth/                # Student & admin login/registration/logout
│   ├── student/             # Dashboard, application form, response & QR download
│   ├── admin/               # Console, detail drawer/page, approve/reject, CSV, audit
│   ├── api/                 # Notifications JSON endpoints & /api/gate/verify
│   ├── utils/               # qr.py, tokens.py, decorators.py, notifications.py
│   ├── templates/           # Jinja2 templates (base, partials, auth, student, admin, errors)
│   └── static/
│       ├── css/             # tokens.css, base.css, components.css, pages/*.css
│       ├── js/              # main.js, animations.js, notifications.js, form-validation.js
│       ├── img/
│       └── qr/              # Generated QR PNGs (gitignored)
├── tests/                   # Pytest suite (auth, passes, security/IDOR, API/gate)
├── instance/                # SQLite database (gitignored)
├── config.py
├── run.py
├── seed.py
├── requirements.txt
├── .env.example
├── .gitignore
├── TESTING.md
├── LICENSE
└── README.md
```

---

## Local Setup

1. **Clone & enter the project**:
   ```bash
   cd smartgate
   ```

2. **Create and activate a virtual environment**:
   ```bash
   # Windows PowerShell
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   # Windows PowerShell
   Copy-Item .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```
   Update `SECRET_KEY`, `QR_SIGNING_SALT`, and admin credentials inside `.env` before production use.

5. **Seed the database & start the server**:
   ```bash
   python seed.py
   python run.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

### Default Seeded Credentials (from `.env.example`)
- **Admin Console** (`/auth/admin/login`): `admin@smartgate.edu` / `Admin@SmartGate2026`
- **Demo Student** (`/auth/login`): `student@smartgate.edu` / `Student@2026`

### Enabling Supabase Auth (Production Login)
1. Create a free project at [supabase.com](https://supabase.com).
2. In **Project Settings → API**, copy your **Project URL** and **anon public key** (plus **service_role key** if you want `seed.py` to auto-create the seeded admin/student in Supabase).
3. Add them to `.env`:
   ```env
   AUTH_PROVIDER=supabase
   SUPABASE_URL=https://your-project-ref.supabase.co
   SUPABASE_ANON_KEY=your-supabase-anon-key
   SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
   ```
4. In Supabase **Authentication → URL Configuration**, add `http://127.0.0.1:5000/auth/reset-password` (and your ngrok HTTPS URL) to **Redirect URLs** so password reset links work across devices.
5. Run `python seed.py` and `python run.py`. For admins created manually in the Supabase Dashboard, set `user_metadata` to `{"role": "admin", "name": "Chief Warden"}`.

---

## Multi-Device & Mobile Testing (No ngrok Required)

### Option A: Same Wi-Fi / LAN (Phone, Tablet, Another Laptop)
1. Connect your PC and your phone/tablet to the **same Wi-Fi network** (or mobile hotspot).
2. Start SmartGate:
   ```bat
   venv\Scripts\python.exe run.py
   ```
   `run.py` binds to `0.0.0.0:5000` (threaded) and automatically prints your LAN URL, e.g.:
   ```text
   SmartGate Server URLs:
     Local:   http://127.0.0.1:5000
     Network: http://192.168.1.25:5000  (open this on phone/tablet/other laptop on same Wi-Fi)
   ```
3. If another device cannot connect, allow TCP port `5000` in Windows Defender Firewall (one-time admin PowerShell command):
   ```powershell
   New-NetFirewallRule -DisplayName "SmartGate Port 5000" -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow
   ```
4. Open `http://<YOUR-LAN-IP>:5000` on your phone/tablet browser.
   - **Gate Scanner over HTTP Wi-Fi**: Since mobile browsers require HTTPS for live video streams, tap **Scan Photo / File** on `/gate/scan` to capture a QR photo directly with your phone camera without needing HTTPS or ngrok.

### Option B: Cloud Hosting (Access Anywhere Without ngrok)
- Deploy to Render, Railway, or a Linux VPS behind HTTPS (`ProxyFix` is pre-configured in `app/__init__.py`).
- Set `AUTH_PROVIDER=supabase`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SESSION_COOKIE_SECURE=true`, and a strong `SECRET_KEY`.

### Option C: Optional ngrok Tunnel
If you still want a temporary public HTTPS link for live video scanning:
```bash
ngrok http 5000
```

---

## Running Tests

```bash
pytest -v
```

See [TESTING.md](TESTING.md) for the QA audit report, edge cases verified, and responsive/theme checklist.

---

## Screenshots

| Landing & Hero | Student Pass Response | Admin Console |
|---|---|---|
| _Add `docs/landing.png` screenshot_ | _Add `docs/response.png` screenshot_ | _Add `docs/admin.png` screenshot_ |

---

## Future Enhancements

- Email / SMS / WhatsApp notifications via background task queue
- Parent OTP verification for overnight or outstation passes
- Multi-campus / hostel warden scoping & role hierarchy
- Native PWA offline pass caching for low-connectivity gates

---

## License

Released under the [MIT License](LICENSE).
