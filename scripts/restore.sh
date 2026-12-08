#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then echo "Usage: restore.sh backup.sql.gz"; exit 2; fi
if [ "${CONFIRM_RESTORE:-}" != "YES" ]; then echo "Set CONFIRM_RESTORE=YES"; exit 3; fi
gzip -dc "$1" | psql "$DATABASE_URL" -v ON_ERROR_STOP=1
echo "Restore completed"
