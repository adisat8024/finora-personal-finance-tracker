# Implementation status

This checklist tracks work against the project brief. It describes source code present in this repository; a page or model does not by itself mean the user workflow is complete or production-ready.

## Foundations present

- [x] React, TypeScript, Vite, React Router, TanStack Query, Recharts, Tailwind, and Capacitor configuration.
- [x] Modular FastAPI routers, SQLAlchemy models, PostgreSQL configuration, and an Alembic initial migration.
- [x] INR decimal database columns, Indian financial-year helpers, user-scoped APIs, and a shared ledger for several transaction types.
- [x] Initial screens and APIs for expenses, income, monthly summaries, banks, credit cards, liabilities, investments, planning, calculators, tax estimates, and imports.
- [x] Expense CSV export and duplicate-aware CSV import foundations.

## Work added in this pass

- [x] Production settings reject debug mode and placeholder/short JWT secrets.
- [x] Docker frontend calls the backend through a same-origin reverse proxy; Vite development proxies `/api` to the local backend.
- [x] Database port is bound to localhost, and Compose requires a configured database password.
- [x] Tokens are scoped to the browser session and the frontend attempts refresh after an expired access token.
- [x] Refresh rejects invalid subjects and inactive/nonexistent users.
- [x] Credit card creation checks shared-limit ownership; statement creation checks card ownership and due/amount consistency.
- [x] Credit card charges respect available limits, bill payments reject overpayment, and loan payments reject principal/payable overruns.
- [x] Expense splits must reconcile to the paid amount; recoveries cannot exceed remaining aggregate or friend balances.
- [x] Recurring confirmations reject replayed/not-due/future payments and advance using calendar intervals; a recurring-payment entry form is available.
- [x] Bank reconciliation and transaction history, credit-card statement/payment/reward actions, and liability payment/history workflows are available in the UI.
- [x] Offline expense writes are tied to the signed-in user and can queue on offline state or network failure.
- [x] Main dashboard screens lazy-load their page modules to reduce the initial JavaScript bundle.
- [x] Capacitor Android platform dependency and native project are present under `frontend/android`.
- [x] Dashboard and analytics display actual monthly income, personal expenses, and investment contributions with period filters.
- [x] Expense PDF and Excel exports are available.
- [x] Tax entry no longer starts with a fabricated salary value.
- [x] Client transaction-date defaults and date arithmetic use Asia/Kolkata rather than UTC date slicing.
- [x] Shared card utilization is based on aggregate pool usage.
- [x] Compose includes a daily PostgreSQL dump service with configurable retention.

## Still required before the brief is complete

- [ ] Implement Android-native biometric authentication and notifications; build an APK; install and validate it on a device.
- [ ] Implement the remaining dashboard cards/charts and upcoming bill, EMI, maturity, and activity sections.
- [ ] Complete module workflows and corrections across all assets, transactions, tax records, calendar events, and friend recovery history.
- [ ] Add transaction edit/correction history, idempotency for every financial write, and concurrency-safe account/limit updates.
- [ ] Complete market-data provider behavior, caching/retries, freshness display, and provider-failure handling.
- [ ] Add secure refresh-token revocation/rotation, login throttling, application PIN lock flow, and a TLS production deployment configuration.
- [ ] Test scheduled backups and restoration procedures against a live PostgreSQL stack.
- [ ] Add full backend API/database/integration tests, responsive browser coverage, and Android tests.
- [ ] Generate API/install documentation for the completed product and validate Windows Chrome, Edge, and Firefox plus supported Android versions.

## Verification in this pass

- Frontend production build: passed.
- Frontend tests: 6 passed.
- Backend tests: not run. The host Python launcher is inaccessible and the Docker daemon is not running in this environment.
- Android project generation: passed. APK build could not finish because downloading Gradle from `services.gradle.org` timed out; no APK or device validation is available yet.
- Dependency audit: npm reported 12 advisories during installation; `npm audit` could not reach the registry, so package-by-package impact remains unverified.
