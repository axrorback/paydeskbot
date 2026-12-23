# API

Manzil: `/api/v1/`. Kirish: `Authorization: Bearer <token>`. Yozuv yaratadigan pul so'rovlari `Idempotency-Key` sarlavhasini talab qiladi. Ro'yxatlar sahifalangan: `{count, next, previous, results}`. Xatolar bitta shaklda: `{code, message, fields}`.

To'liq sxema lokal ishlab chiqishda (`DJANGO_DEBUG=1`): `/api/docs/`.

| Yo'l | Usul | Vazifasi |
|---|---|---|
| `auth/telegram/` | POST | Telegram initData bilan kirish |
| `auth/web/` | POST | Botdan olingan bir martalik havola bilan kirish |
| `auth/session/` | GET, DELETE | Sessiya holati, chiqish |
| `auth/2fa/setup/`, `auth/2fa/verify/` | POST | Ikki bosqichli tasdiqlash |
| `me/` | GET, PATCH | Profil |
| `users/`, `users/{id}/` | GET, POST, PATCH | Foydalanuvchilar va imkoniyatlar |
| `users/{id}/invite/` | POST | Taklif havolasi (`artists`, `producers` uchun ham bor) |
| `capabilities/` | GET | Imkoniyatlar ro'yxati |
| `artists/`, `artists/{id}/` | GET, POST, PATCH | San'atkorlar |
| `artists/{id}/photo/` | GET, POST | Rasm |
| `producers/`, `producers/{id}/` | GET, POST, PATCH | Produserlar |
| `services/`, `services/{id}/` | GET, POST, PATCH | Xizmatlar |
| `services/{id}/transition/` | POST | Holatni o'zgartirish |
| `services/{id}/income/`, `refund/` | POST | Tushum, qaytarish |
| `services/{id}/attachments/` | POST | Fayl biriktirish |
| `services/{id}/attachments/{file}/` | GET | Faylni olish |
| `services/{id}/settlement/` | GET | Hisob-kitob, oldindan ko'rish, tarix |
| `services/{id}/settlement/approve/` | POST | Tasdiqlash (`fingerprint` kerak) |
| `services/{id}/settlement/adjust/`, `reverse/` | POST | Tuzatish, bekor qilish |
| `expenses/`, `expenses/{id}/` | GET, POST | Xarajatlar |
| `expenses/{id}/approve/`, `reject/`, `cancel/` | POST | Xarajat bo'yicha qaror |
| `expenses/{id}/receipt/` | GET | Chek |
| `shares/`, `shares/{id}/` | GET | Ulushlar va qoldiqlar |
| `shares/{id}/payouts/` | POST | To'liq yoki qisman to'lov |
| `payments/`, `payments/{id}/` | GET | To'lovlar |
| `payments/{id}/confirm/`, `fail/`, `cancel/` | POST | To'lov holati |
| `transactions/` | GET | Ledger |
| `settings/finance/` | GET, PUT | Komissiya va standart ulush |
| `agreements/` | GET | Tanlangan juftlik uchun amaldagi kelishuv |
| `dashboard/` | GET | Rolga mos dashboard |
| `reports/` | GET | Hisobot: davr, sana oralig'i, san'atkor |
| `reports/export/` | GET | PDF yoki Excel |
| `downloads/` | POST | 2 daqiqalik imzolangan yuklab olish havolasi |
| `downloads/{token}/` | GET | Faylni olish, ruxsat qayta tekshiriladi |
| `notifications/`, `unread/`, `read/` | GET, POST | Xabarnomalar |
| `audit-logs/` | GET | Audit jurnali |

`/health/live/` jarayon tirikligini, `/health/ready/` baza va Redis bilan aloqani tekshiradi.
