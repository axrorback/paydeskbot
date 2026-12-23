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
