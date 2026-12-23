#!/bin/sh
# Baza va fayllarning kunlik nusxasi. `backup.sh once` bir marta, `backup.sh loop` har kuni ishlaydi.
set -eu
umask 077

backup() {
  stamp=$(date -u +%Y%m%d-%H%M%S)
  pg_dump --format=custom --file="/backups/db-$stamp.partial"
  # O'qib bo'lmaydigan nusxa saqlanmasin.
  pg_restore --list "/backups/db-$stamp.partial" >/dev/null
  tar -czf "/backups/media-$stamp.partial" -C /media .
  mv "/backups/db-$stamp.partial" "/backups/db-$stamp.dump"
  mv "/backups/media-$stamp.partial" "/backups/media-$stamp.tar.gz"
  find /backups -maxdepth 1 \( -name 'db-*.dump' -o -name 'media-*.tar.gz' \) -mtime "+$BACKUP_KEEP_DAYS" -delete
  echo "Nusxa tayyor: $stamp"
}

case "${1:-once}" in
  once) backup ;;
  loop)
    while true; do
      # `if` ichida set -e o'chadi, shuning uchun alohida jarayon.
      if /bin/sh "$0" once; then sleep 86400; else echo "Nusxa olinmadi, 10 daqiqadan keyin qayta" >&2; sleep 600; fi
    done
    ;;
esac
