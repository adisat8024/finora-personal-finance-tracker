#!/bin/sh
set -eu

umask 077
retention_days="${BACKUP_RETENTION_DAYS:-30}"

while :; do
  stamp="$(date +%Y%m%d_%H%M%S)"
  tmp="/backups/.wealthpulse_${stamp}.sql.tmp"
  final="/backups/wealthpulse_${stamp}.sql"

  if pg_dump -h "$PGHOST" -p "${PGPORT:-5432}" -U "$PGUSER" -d "$PGDATABASE" > "$tmp"; then
    mv "$tmp" "$final"
    find /backups -type f -name 'wealthpulse_*.sql' -mtime "+${retention_days}" -delete
  else
    rm -f "$tmp"
  fi

  sleep 86400
done
