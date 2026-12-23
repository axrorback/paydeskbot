# Serverga o'rnatish

Kerak bo'ladi: Docker va Docker Compose o'rnatilgan Linux server (kamida 2 GB RAM), shu serverga qaragan domen, 80 va 443 portlar ochiq, @BotFather bergan bot tokeni.

## Birinchi o'rnatish

```bash
git clone https://github.com/axrorback/paydeskbot.git && cd paydeskbot
cp .env.example .env && chmod 600 .env    # qiymatlarni to'ldiring
docker compose up -d --build
docker compose ps
curl https://SIZNING-DOMEN/health/ready/
```

Migratsiyalar avtomatik bajariladi, HTTPS sertifikatini Caddy o'zi oladi va yangilaydi.

Birinchi administrator (Telegram ID ni @userinfobot dan bilish mumkin):

```bash
docker compose exec backend python manage.py create_admin --telegram-id 123456789 --name "Ism Familiya"
```

Keyin botga `/start` yozing. Web App birinchi ochilganda 2FA ni Google Authenticator kabi ilovaga ulashni so'raydi. Menyu tugmasini bot ishga tushganda o'zi sozlaydi.

Telefon yo'qolsa: `docker compose exec backend python manage.py reset_2fa --telegram-id 123456789`.

## Mavjud nginx ortida

Serverda 80 va 443 portlarni nginx band qilgan bo'lsa, PayDeskBot ichki portda ishlaydi, HTTPS ni nginx va certbot beradi. `.env` ga qo'shing (`DOMAIN` ham to'ldirilgan bo'lsin):

```bash
SITE_ADDRESS=:80
HTTP_PORT=127.0.0.1:8077
HTTPS_PORT=127.0.0.1:8443
TRUSTED_PROXIES=private_ranges
```

`/etc/nginx/sites-available/paydesk`:

```nginx
server {
    listen 80;
    server_name paydesk.example.uz;
    client_max_body_size 12m;

    location / {
        proxy_pass http://127.0.0.1:8077;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/paydesk /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d paydesk.example.uz
docker compose up -d --build
```

`TRUSTED_PROXIES` bo'lmasa audit jurnalida hamma foydalanuvchi bitta IP bilan chiqadi va kirish limiti hammaga umumiy bo'ladi. Uni `HTTP_PORT` dagi `127.0.0.1:` siz yoqmang: port internetga ochiq bo'lsa, IP manzilni soxtalashtirish mumkin. To'g'ridan-to'g'ri (nginxsiz) o'rnatishda bu to'rttasi kerak emas.

## Yangilash

```bash
docker compose exec backup sh /backup.sh once
git pull && docker compose up -d --build
```

## Backup va tiklash

`backup` konteyneri ishga tushganda va keyin har 24 soatda bazadan (`db-*.dump`) hamda fayllardan (`media-*.tar.gz`) nusxa oladi, `BACKUP_KEEP_DAYS` kundan eskisini o'chiradi. Tiklash:

```bash
ls backups
deploy/restore.sh 20261224-030000
```

Skript tasdiq so'raydi va almashtirishdan oldin joriy holatdan ham nusxa oladi. CI har o'zgarishda nusxa olib, undan tiklab tekshiradi.

Nusxalar shu serverning o'zida turadi. Server yo'qolsa ular ham yo'qoladi, shuning uchun `backups` papkasini boshqa joyga ko'chirib turing (`rclone`, `rsync`) va `.env` ni alohida, xavfsiz joyda saqlang: `DJANGO_SECRET_KEY` yo'qolsa administratorlar 2FA ni qayta sozlashi kerak bo'ladi.

## Kuzatuv

- `docker compose logs -f backend worker bot`. Har satrda `request=` identifikatori bor, u audit yozuvida ham saqlanadi.
- `/health/ready/` ni tashqi monitoringga ulang.
- Botning faqat bitta nusxasi ishlashi kerak, `--scale bot` qilinmaydi.

## Muhit o'zgaruvchilari

Majburiylari `.env.example` da. Compose qolganini o'zi beradi. To'liq ro'yxat va standart qiymatlar: `backend/config/settings.py`.
