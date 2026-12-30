#!/bin/sh
# One backup: written, restored on trial, encrypted, and old ones deleted. In the tools image, by
# deploy/deadlock.sh. Set BACKUP_RECIPIENT to the public key of `age`. Without it, the file stays
# readable for anybody who gets hold of it.
set -eu
folder=/backups
file=$(python -m app.backup create --folder "$folder" | sed -n 's/^Created //p')
trap 'rm -f "$file.age.unfinished"' EXIT
python -m app.backup verify "$file"
if [ -n "${BACKUP_RECIPIENT:-}" ]; then
  umask 077
  age --recipient "$BACKUP_RECIPIENT" --output "$file.age.unfinished" "$file"
  mv "$file.age.unfinished" "$file.age"
  rm "$file"
  file=$file.age
else
  echo "WARNING: not encrypted, because BACKUP_RECIPIENT is empty. Do not copy it elsewhere." >&2
fi
python -m app.backup prune --folder "$folder" --days "${BACKUP_DAYS:-7}"
echo "Backup: $(basename "$file")"
