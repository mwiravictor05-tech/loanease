# LoanEase - Loan Management System

LoanEase is a web-based loan application and management system built for small lenders, SACCOs, chamas, and micro-lending businesses in Kenya. Applicants can apply online, estimate repayments, and track their application status, while administrators review, approve, or reject applications from a secure dashboard.

**Live Demo:** https://loanease-en3m.onrender.com

> Note: The live demo may take 30-60 seconds to load on first visit due to free-tier hosting sleep.

## Features

### For Applicants
- Online loan application form
- Live monthly repayment calculator
- Instant Application ID after submission
- Track application status by ID (Pending / Approved / Rejected)
- Mobile-responsive design

### For Administrators
- Secure admin login
- View all loan applications in one dashboard
- Approve or reject applications
- Applicant details: name, email, phone, amount, interest rate, term, and monthly repayment

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn
- **Frontend:** HTML, CSS, JavaScript
- **Database:** PostgreSQL (production), SQLite (local development)
- **ORM:** SQLAlchemy
- **Hosting:** Render

## Project Structure

```text
LoanEase/
├── main.py              # FastAPI app and API routes
├── auth.py              # Admin authentication
├── database.py          # Database connection and models
├── requirements.txt
├── templates/
│   ├── index.html       # Public homepage and application form
│   └── admin.html       # Admin dashboard
└── static/
    ├── style.css
    └── script.js
```

## Getting Started (Local Development)

### 1. Clone the repository

```powershell
git clone <your-repo-url>
cd LoanEase
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Set environment variables

Create a `.env` file in the project root. Never commit this file to GitHub.

```env
DATABASE_URL=your_postgresql_connection_string
ADMIN_USERNAME=your_admin_username
ADMIN_PASSWORD_HASH=your_hashed_admin_password
SECRET_KEY=your_long_random_secret_key
```

> For local development without `DATABASE_URL`, the app can fall back to a local SQLite database if configured in `database.py`.

### 5. Run the app

```powershell
uvicorn main:app --reload
```

Open in your browser:

- Homepage: http://127.0.0.1:8000
- Admin: http://127.0.0.1:8000/admin
- API Docs: http://127.0.0.1:8000/docs

## Deployment (Render)

1. Push the project to GitHub.
2. Create a **PostgreSQL** database on Render.
3. Create a **Web Service** from the GitHub repo.
4. Set the start command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

5. In the Web Service **Environment** settings, add:
   - `DATABASE_URL` = Internal Database URL from your Render PostgreSQL database (starts with `postgres://`, not `https://`)
   - Admin and secret key variables listed above
6. Deploy and open your `https://your-app.onrender.com` URL.

## API Overview

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/` | Homepage |
| GET | `/admin` | Admin dashboard |
| POST | `/api/applications` | Submit a loan application |
| GET | `/api/applications/{id}` | Track application status |
| GET | `/api/admin/applications` | List applications (admin only) |

> Endpoint names may vary by version. See `/docs` for the live API reference.

## Screenshots

Add screenshots here before sharing or selling:

- `screenshots/homepage.png`
- `screenshots/application-form.png`
- `screenshots/admin-dashboard.png`

## Roadmap

- [ ] Repayment schedule and payment ledger
- [ ] M-Pesa Daraja integration (STK Push repayments, B2C disbursement)
- [ ] SMS/email notifications
- [ ] Phone OTP verification
- [ ] KYC document uploads
- [ ] Credit scoring and CRB checks
- [ ] Audit log and reports
- [ ] Custom domain and branding per client

## Disclaimer

LoanEase is software for managing loan applications. It is not a licensed lending institution. Operators are responsible for obtaining any required licences, including Central Bank of Kenya requirements for digital credit providers, and for complying with Kenyan data protection and consumer protection laws before lending to the public.

## Licence

All rights reserved. This software may not be copied, resold, or redistributed without permission from the owner.

## Contact

For installation, customization, or support, contact the developer.
