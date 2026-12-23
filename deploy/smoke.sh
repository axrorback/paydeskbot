#!/bin/sh
# Yig'ilgan imidjlar birga ishlashini tekshiradi: CI uchun, haqiqiy serverda ishga tushirilmaydi.
set -eux
cd "$(dirname "$0")/.."
work=$(mktemp -d)
cat > "$work/env" <<ENV
DOMAIN=localhost
SITE_ADDRESS=http://localhost
HTTP_PORT=8088
HTTPS_PORT=8443
DJANGO_SECRET_KEY=smoke-only-smoke-only-smoke-only-smoke-only-smoke
POSTGRES_PASSWORD=smoke-only
TELEGRAM_BOT_TOKEN=123456:SMOKE
TELEGRAM_BOT_USERNAME=smoke_bot
BACKUP_DIR=$work/backups
ENV
export COMPOSE_ENV_FILES="$work/env" COMPOSE_PROJECT_NAME=paydesk-smoke BACKUP_DIR="$work/backups"
trap 'code=$?; [ $code = 0 ] || docker compose logs --tail 60; docker compose down -v --remove-orphans; exit $code' EXIT
site=http://localhost:8088

# Bot haqiqiy tokensiz ishlamaydi, shuning uchun bu yerda ishga tushirilmaydi.
docker compose up -d --no-build --wait db redis backend worker beat web backup

curl -fsS "$site/health/ready/" | grep '"status":"ok"'
curl -fsS "$site/services/1" | grep '<div id="root">'
curl -fsSI "$site/" | grep -i 'content-security-policy'
[ "$(curl -s -o /dev/null -w '%{http_code}' "$site/assets/yoq.js")" = 404 ]
[ "$(curl -s -o /dev/null -w '%{http_code}' "$site/api/v1/me/")" = 401 ]

# Backend ko'rgan IP kirish limiti kalitida qoladi.
login_ip() {
  docker compose exec -T redis redis-cli flushdb >/dev/null
  curl -s -o /dev/null -X POST -H "X-Forwarded-For: $1" "$site/api/v1/auth/telegram/"
  docker compose exec -T redis redis-cli --raw keys '*throttle_auth_*' | tr -d '\r' | sed 's/.*throttle_auth_//'
}
# To'g'ridan-to'g'ri ulanishda mijoz yuborgan manzilga ishonilmaydi.
direct=$(login_ip 203.0.113.7)
[ -n "$direct" ] && [ "$direct" != 203.0.113.7 ]
# Nginx ortida u qo'shgan oxirgi manzil olinadi, mijoz o'zi yozgani emas.
SITE_ADDRESS=:80 TRUSTED_PROXIES=private_ranges docker compose up -d --no-build --no-deps --wait web
[ "$(login_ip '6.6.6.6, 203.0.113.7')" = 203.0.113.7 ]
docker compose up -d --no-build --no-deps --wait web

count() { docker compose exec -T db psql -U paydesk -tAc 'select count(*) from accounts_user'; }
admin() { docker compose exec -T backend python manage.py create_admin --telegram-id "$1" --name Smoke; }
docker compose exec -T backend python manage.py check --deploy --fail-level ERROR
admin 1001
docker compose exec -T backend sh -c 'echo fayl > /data/media/smoke.txt'
docker compose exec -T backup sh /backup.sh once
stamp=$(docker compose exec -T backup sh -c 'ls /backups/db-*.dump' | sort | tail -1 | sed 's/.*db-\(.*\)\.dump/\1/' | tr -d '\r')
admin 1002
docker compose exec -T backend rm /data/media/smoke.txt
[ "$(count)" = 2 ]

RESTORE_SERVICES="backend worker beat web backup" sh deploy/restore.sh "$stamp" <<ANSWER
ha
ANSWER
[ "$(count)" = 1 ]
[ "$(docker compose exec -T backend cat /data/media/smoke.txt)" = fayl ]
curl -fsS --retry 10 --retry-all-errors --retry-delay 2 "$site/health/ready/"
echo SMOKE OK
