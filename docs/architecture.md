# Arxitektura

Repozitoriy ish boshlanganda bo'sh edi, shuning uchun hamma narsa noldan qurilgan. Yondashuv: bitta kod bazasidagi modulli monolit. Web App va bot bir xil servis qatlamini chaqiradi, moliyaviy qoida faqat bitta joyda yoziladi.

```mermaid
flowchart LR
  TG[Telegram] --- BOT[bot: aiogram 3]
  U1[Telegram Web App] --> C[Caddy: HTTPS, statik fayllar]
  U2[Desktop brauzer] --> C
  C -->|/api, /health| API[backend: Django + DRF]
  API --> S[Servis qatlami]
  BOT --> S
  S --> PG[(PostgreSQL)]
  S --> R[(Redis: kesh, navbat, FSM)]
  BEAT[beat] --> R
  R --> W[worker: Celery]
  W --> S
  W -->|xabarnomalar| TG
  BK[backup] --> PG
```

## Modullar

| Modul | Vazifasi |
|---|---|
| `core` | pul bilan ishlash, xatolar, ruxsatlar, DB triggerlari, health check |
| `accounts` | foydalanuvchi, rol va imkoniyatlar, Telegram kirish, 2FA, sessiya |
| `artists`, `producers` | san'atkor va produserlar |
| `services` | xizmatlar va ularning holatlari, fayllar |
| `expenses` | xarajat kiritish va tasdiqlash |
| `finance` | hisoblash formulasi, standart kelishuv |
| `settlements` | hisob-kitob snapshoti, ulushlar, tuzatish, bekor qilish |
| `transactions` | to'lovlar va o'zgarmas ledger |
| `notifications` | xabarnoma navbati va Telegramga yetkazish |
| `reports` | dashboard, hisobotlar, PDF, Excel |
| `audit` | audit jurnali |
| `bot` | Telegram bot |

## Hisoblash

```text
sof foyda     = tushum − tasdiqlangan xarajatlar
komissiya     = sof foyda × komissiya foizi        (standart 10%)
taqsimlanadi  = sof foyda − komissiya
san'atkor     = taqsimlanadi × san'atkor foizi
produser      = taqsimlanadi − san'atkor
```

- Hisob faqat haqiqatda **tushgan** puldan qilinadi, kelishilgan summadan emas.
- Sof foyda nol yoki manfiy bo'lsa komissiya va ulushlar nol bo'ladi.
- Summalar `Decimal`, butun so'mgacha yaxlitlanadi. Produser ulushi qoldiq sifatida olinadi, shuning uchun yig'indi doim aniq chiqadi.
- Foizlar ustuvorligi: xizmatdagi kelishuv, san'atkor standarti, produser standarti, tizim standarti. Produser bo'lmasa san'atkor 100% oladi.
- API pulni satr ko'rinishida qaytaradi (`"4320000.00"`). Frontend pulni hisoblamaydi, faqat ko'rsatadi.

## Moliyaviy xavfsizlik

- `Transaction` va `AuditLog` jadvallarida `UPDATE` va `DELETE` ni PostgreSQL triggeri rad etadi. Xato teskari yozuv bilan tuzatiladi.
- Hisob-kitobni tasdiqlashda foydalanuvchi ko'rgan raqamlar izi (`fingerprint`) yuboriladi. Orada xarajat yoki tushum o'zgargan bo'lsa, server rad etadi.
- Tasdiqlangan hisob-kitob o'zgartirilmaydi. Tuzatish alohida `SettlementAdjustment` yozuvi, bekor qilish esa eskisini `REVERSED` qiladi, keyingisi yangi `revision` bo'ladi.
- Bitta xizmat bo'yicha barcha pul amallari qator qulfi bilan ketma-ket bajariladi.
- Pul yaratadigan so'rovlar `Idempotency-Key` talab qiladi: tugma ikki marta bosilsa ham bitta yozuv chiqadi.

## Kirish va ruxsatlar

- Telegram `initData` imzosi va yoshi serverda tekshiriladi. Desktop uchun bot `/login` buyrug'iga bir martalik havola beradi.
- Administrator uchun Web App'da TOTP (ikki bosqichli tasdiqlash) majburiy. Sessiya tokenlari bazada faqat hash ko'rinishida turadi.
- Bot TOTP so'ramaydi, shuning uchun ulush to'lash va hisob-kitobni tasdiqlash faqat Web App'da.
- Ruxsat uch qatlam: rol, administrator o'chira oladigan imkoniyatlar, va obyekt darajasi (produser va san'atkor faqat o'z xizmatlarini ko'radi, begonasi 404 qaytaradi).

| Imkoniyat | Admin | Produser | San'atkor |
|---|:-:|:-:|:-:|
| Foydalanuvchi, san'atkor, produser, sozlamalar | ✓ | | |
| Xizmat, tushum, qaytarish | ✓ | | |
| Xarajat kiritish | ✓ | ✓ | |
| Xarajatni tasdiqlash | ✓ | | |
| Hisob-kitob, ulush to'lash | ✓ | | |
| Hisobot ko'rish va yuklab olish | ✓ | o'ziniki | o'ziniki |
| Administrator komissiyasini ko'rish | ✓ | | |
| Audit jurnali | ✓ | | |

## Xabarnomalar

Xabar avval bazaga, moliyaviy amal bilan bitta tranzaksiyada yoziladi. Celery uni Telegramga yuboradi, har 30 soniyada qolib ketganlarini qayta oladi. Telegram 429 qaytarsa hamma yuborish to'xtab turadi, ko'pi bilan 8 marta urinadi. Broker ishlamay qolsa ham pul amali to'xtamaydi.
