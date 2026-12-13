# Backup & Restoration Guide

## Automatic Docker backup

The `backup` Compose service creates a PostgreSQL dump immediately after the database becomes healthy and then every 24 hours. Dumps are written to `./backups`; `BACKUP_RETENTION_DAYS` controls cleanup (30 days by default). Check the service logs and confirm that recent dump files are present.

Backup files contain sensitive financial records. Restrict access to the backup directory and include it in an encrypted off-device backup plan.

## Manual PostgreSQL Backup (Windows PowerShell)
Run from the repository root:
```powershell
.\scripts\backup.ps1
```
This creates a timestamped `.sql` dump in `./backups/wealthpulse_YYYYMMDD_HHMMSS.sql`.

## Restore from Backup
```powershell
.\scripts\restore.ps1 -BackupFile .\backups\wealthpulse_20261211_233000.sql
```

## Historical Preservation Policy
- Financial records (`expenses`, `income`, `account_transactions`, `stock_purchase_lots`, `stock_sales`, `liabilities`, `loan_installments`, `bonds`) are never automatically deleted.
- All mutations are logged in the immutable `audit_logs` table.
- Offline transactions entered on Android or Windows while disconnected are queued in IndexedDB with a unique `client_tx_id` UUID and synchronized idempotently upon reconnection.
