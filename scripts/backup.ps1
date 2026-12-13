# PowerShell PostgreSQL Backup Script for WealthPulse
param(
    [string]$BackupDir = ".\backups",
    [string]$ContainerName = "wealthpulse_db",
    [string]$DbUser = "wealthpulse",
    [string]$DbName = "wealthpulse_db"
)

if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupFile = Join-Path $BackupDir "wealthpulse_$Timestamp.sql"

Write-Host "Creating PostgreSQL backup at $BackupFile..."
docker exec -t $ContainerName pg_dump -U $DbUser -d $DbName --clean --if-exists > $BackupFile

if ($LASTEXITCODE -eq 0) {
    Write-Host "Backup completed successfully: $BackupFile" -ForegroundColor Green
} else {
    Write-Error "Backup failed with exit code $LASTEXITCODE"
}
