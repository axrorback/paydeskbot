# User flow va navigatsiya

## Xizmat holatlari

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> CONFIRMED: tasdiqlash
  CONFIRMED --> IN_PROGRESS: boshlash
  CONFIRMED --> COMPLETED: yakunlash
  IN_PROGRESS --> COMPLETED: yakunlash
  COMPLETED --> SETTLEMENT_PENDING: hisob-kitobga yuborish
  SETTLEMENT_PENDING --> COMPLETED: qaytarish
  SETTLEMENT_PENDING --> SETTLED: hisob-kitobni tasdiqlash
  SETTLED --> SETTLEMENT_PENDING: hisob-kitobni bekor qilish
  DRAFT --> CANCELLED
  CONFIRMED --> CANCELLED
  IN_PROGRESS --> CANCELLED
```

Qoralamani faqat administrator ko'radi. San'atkor va produserga xabar tasdiqlashdan keyin boradi.

## Asosiy oqim

```mermaid
sequenceDiagram
  actor A as Administrator
  actor P as Produser
  actor S as San'atkor
  participant D as PayDeskBot
  A->>D: Xizmat yaratadi
  D-->>P: Yangi xizmat
  D-->>S: Yangi xizmat
  A->>D: Tushumni kiritadi
  P->>D: Xarajat kiritadi
  D-->>A: Tasdiqlash kerak
  A->>D: Xarajatni tasdiqlaydi
  A->>D: Yakunlaydi, hisobni ko'rib tasdiqlaydi
  D-->>P: Ulushingiz tayyor
  D-->>S: Ulushingiz tayyor
  A->>D: To'lov kiritadi (to'liq yoki qisman)
  D-->>S: To'lov va qoldiq
```

## Kirish

```mermaid
flowchart TD
  I[Administrator taklif havolasini yuboradi] --> B[Botda /start]
  B --> M[Rolga mos menyu]
  M --> W[Web App]
  M -->|/login| L[Bir martalik havola, desktop brauzer]
  W --> Q{Administratormi?}
  L --> Q
  Q -->|ha| T[2FA kod] --> H[Dashboard]
  Q -->|yo'q| H
```

## Navigatsiya

Telefonda pastki panelda birinchi to'rtta bo'lim va «Yana», desktopda yon panelda hammasi.

| Administrator | Produser | San'atkor |
|---|---|---|
| Asosiy | Asosiy | Balansim |
| Xizmatlar | San'atkorlarim | Xizmatlarim |
| Xarajatlar | Xizmatlar | To'lovlarim |
| To'lovlar | Xarajatlar | Xarajatlar |
| San'atkorlar, Produserlar | Mening ulushim | Pul harakati |
| Tranzaksiyalar, Hisobotlar | Pul harakati, Hisobotlar | Hisobotlar |
| Bildirishnomalar, Sozlamalar, Profil | Bildirishnomalar, Profil | Bildirishnomalar, Profil |
