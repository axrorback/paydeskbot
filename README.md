# PayDeskBot

San'atkorlar uchun billing va moliyaviy boshqaruv platformasi: Telegram bot va Telegram Web App.

Bir xizmat (to'y, birrov, konsert, xususiy tadbir) bo'yicha tushum, tasdiqlangan xarajatlar, administrator komissiyasi hamda san'atkor va produser ulushlarini hisoblaydi, to'lovlarni kuzatadi va hisobot beradi.

**Stack:** Django 6, DRF, PostgreSQL, Redis, Celery, aiogram 3, React, TypeScript, Vite, Tailwind, Docker Compose, Caddy.

## Hujjatlar

- [Arxitektura, hisoblash qoidalari, ruxsatlar](docs/architecture.md)
- [ERD](docs/erd.md)
- [API](docs/api.md)
- [User flow va navigatsiya](docs/user-flow.md)
- [Wireframe](docs/wireframes.md)
- [Serverga o'rnatish, backup, tiklash](docs/deployment.md)

## Lokal ishga tushirish

Python 3.13, Node 22, PostgreSQL va Redis kerak.

```bash
docker run -d -p 5432:5432 -e POSTGRES_USER=paydesk -e POSTGRES_PASSWORD=paydesk -e POSTGRES_DB=paydesk postgres:17-alpine
docker run -d -p 6379:6379 redis:7-alpine

export DJANGO_DEBUG=1 DJANGO_SECRET_KEY=dev POSTGRES_PASSWORD=paydesk TELEGRAM_BOT_TOKEN=123456:DEV

cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver            # http://localhost:8000/api/docs/
celery -A config worker -B            # xabarnomalar, alohida terminalda
python manage.py runbot               # haqiqiy bot tokeni bilan

cd ../frontend
npm ci && npm run dev                 # http://localhost:5173
```

## Tekshiruvlar

```bash
cd backend && ruff check . && pytest -n auto
cd frontend && npm run lint && npm test && npm run build
cd frontend && npm run e2e            # haqiqiy brauzer, telefon va desktop
docker compose build && deploy/smoke.sh   # imidjlar, backup va tiklash
```
