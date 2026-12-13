# PowerShell PostgreSQL Restore Script for WealthPulse
param(
    [Parameter(Mandatory=$true)][string]$BackupFile,
    [string]$ContainerName = "wealthpulse_db",
    [string]$DbUser = "wealthpulse",
    [string]$DbName = "wealthpulse_db"
)

if (-not (Test-Path $BackupFile)) {
    Write-Error "Backup file not found: $BackupFile"
    exit 1
}

Write-Host "Restoring $BackupFile into $DbName..."
Get-Content $BackupFile -Raw | docker exec -i $ContainerName psql -U $DbUser -d $DbName

if ($LASTEXITCODE -eq 0) {
    Write-Host "Database restored successfully." -ForegroundColor Green
} else {
    Write-Error "Restore failed with exit code $LASTEXITCODE"
}
