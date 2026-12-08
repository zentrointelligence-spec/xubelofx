#!/bin/sh
set -eu
backup_dir=${BACKUP_DIR:-/backups}
mkdir -p "$backup_dir"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
file="$backup_dir/fxledger-$stamp.sql.gz"
pg_dump "$DATABASE_URL" | gzip > "$file"
find "$backup_dir" -type f -name "fxledger-*.sql.gz" -mtime +${BACKUP_RETENTION_DAYS:-30} -delete
echo "$file"
