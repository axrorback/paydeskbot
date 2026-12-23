#!/bin/sh
# Nusxadan tiklash: deploy/restore.sh 20261224-030000
# Joriy baza va fayllar o'rniga nusxadagisi qo'yiladi, avval joriy holatdan nusxa olinadi.
set -eu
cd "$(dirname "$0")/.."
stamp=${1:?Nusxa vaqti kerak, masalan 20261224-030000}
dir=${BACKUP_DIR:-./backups}
test -f "$dir/db-$stamp.dump" && test -f "$dir/media-$stamp.tar.gz" || { echo "Nusxa topilmadi: $stamp" >&2; exit 1; }

printf "Joriy ma'lumotlar %s nusxasi bilan almashtiriladi. Davom etish uchun 'ha' yozing: " "$stamp"
read -r answer
[ "$answer" = ha ] || exit 1

docker compose stop web bot beat worker backend
docker compose run --rm -T backup once
docker compose run --rm -T --entrypoint sh backup -c "
  set -eu
  dropdb --force paydesk && createdb paydesk
  pg_restore --exit-on-error --no-owner --dbname=paydesk /backups/db-$stamp.dump"
docker compose run --rm -T --no-deps --user root -v "$(cd "$dir" && pwd):/backups:ro" backend sh -c "
  set -eu
  find /data/media -mindepth 1 -delete
  tar -xzf /backups/media-$stamp.tar.gz -C /data/media"
# RESTORE_SERVICES bo'sh bo'lsa hammasi ishga tushadi.
# shellcheck disable=SC2086
docker compose up -d --wait ${RESTORE_SERVICES:-}
echo "Tiklandi: $stamp"
