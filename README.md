# WealthPulse — Personal Finance & Investment Management System

A work-in-progress Personal Finance & Investment Management application targeting **Windows (Web)** and **Android (Capacitor)** with a shared **FastAPI + PostgreSQL** backend. It includes production deployment configuration but no hosted server or built Android APK.

This repository includes Docker-based local and production web deployment configurations. It does not include a hosted server or a built Android APK.

## Key Features
- **Central Financial Accounting Layer**: Double-entry-inspired `AccountTransaction` ledger preventing double-counting across Bank Accounts, Expenses, Credit Cards, Loans, Stocks, Mutual Funds, NPS, and Bonds.
- **Indian Financial Standards**: Default `INR (₹)` with Indian numbering (`₹1,00,000.00`), `Asia/Kolkata` timezone, and April–March Financial Year (`FY 2026-27`).
- **Current implementation**: React pages and API foundations cover expenses, accounts, credit cards, liabilities, investments, planning, tax estimates, imports, and reports. Coverage and verification are incomplete; see [implementation status](docs/IMPLEMENTATION_STATUS.md).
- **Backups**: Docker Compose runs a daily PostgreSQL dump to `./backups` and applies the configured retention period; manual backup and restore scripts are also available.

## Quick Start (Windows / Docker)
1. Copy `.env.example` to `.env`. Set `APP_ENV=development` for a local development stack, or keep production mode and replace `SECRET_KEY` with a unique 64-character hex value and `POSTGRES_PASSWORD` with a strong password. Never commit `.env`.
2. Start the full stack:
   ```powershell
   docker compose up --build -d
   ```
3. Access:
   - **Windows Web App**: http://localhost:3000
   - **FastAPI Swagger Docs**: http://localhost:8000/api/docs
   - **Health Check**: http://localhost:8000/health

## Always-on website deployment
See [Production Deployment](docs/DEPLOYMENT.md) for a VPS, domain, HTTPS, account setup, and backup instructions. A hosted VPS runs independently of this computer.

## Running Tests
- **Frontend & Financial Calculation Tests**:
  ```powershell
  cd frontend
  npm test
  ```
- **Backend Accounting & API Tests**:
  ```powershell
  cd backend
  pytest -v
  ```

## Documentation
- [Financial Formulas & Accounting Rules](docs/FINANCIAL_FORMULAS.md)
- [Android APK Build Guide (Capacitor)](docs/ANDROID_BUILD.md)
- [Backup & Restoration Guide](docs/BACKUP_RESTORE.md)

