# ERD

```mermaid
erDiagram
  User ||--o| Artist : profil
  User ||--o| Producer : profil
  User ||--o{ AuthSession : ""
  User ||--o{ OneTimeToken : ""
  User ||--o{ AuditLog : ""
  User ||--o{ Notification : ""
  Producer |o--o{ Artist : biriktirilgan
  Artist ||--o{ Service : ""
  Producer |o--o{ Service : ""
  Service ||--o{ ServiceAttachment : ""
  Service ||--o{ Expense : ""
  Service ||--o{ Payment : ""
  Service ||--o{ Settlement : revision
  Settlement ||--o{ SettlementShare : ""
  Settlement ||--o{ SettlementAdjustment : ""
  SettlementShare |o--o{ Payment : "ulush to'lovi"
  Service ||--o{ Transaction : ledger
  Payment |o--o{ Transaction : ""
  Expense |o--o{ Transaction : ""
  Settlement |o--o{ Transaction : ""
  SettlementAdjustment |o--o{ Transaction : ""
  Transaction |o--o| Transaction : reversal_of

  User {
    string role "ADMIN PRODUCER ARTIST"
    bigint telegram_id UK
    array revoked_capabilities
    string totp_secret "shifrlangan"
  }
  Artist {
    decimal default_percentage
    file photo
  }
  Producer {
    decimal default_percentage
  }
  FinanceSettings {
    decimal admin_percentage
    decimal artist_percentage
  }
  Service {
    string title
    string service_type
    string status "7 holat"
    date event_date
    decimal agreed_amount
    decimal admin_percentage
    decimal artist_percentage
    decimal producer_percentage
    string idempotency_key
  }
  Expense {
    string category "7 kategoriya"
    decimal amount
    string status "PENDING APPROVED REJECTED CANCELLED"
    file receipt
  }
  Settlement {
    int revision
    string status "APPROVED REVERSED"
    decimal gross_income
    decimal approved_expenses
    decimal net_profit
    decimal admin_commission
    decimal artist_share
    decimal producer_share
  }
  SettlementShare {
    string recipient_type
    decimal amount
    decimal paid_amount
    decimal reserved_amount
    string status "PENDING PARTIAL PAID CANCELLED"
  }
  Payment {
    string kind "INCOME REFUND PAYOUT"
    string status "PENDING PAID FAILED CANCELLED"
    decimal amount
    string method
  }
  Transaction {
    string type "7 tur"
    string bucket
    decimal amount "ishorali, o'zgarmas"
  }
  AuditLog {
    string action
    string object_type
    json old_values
    json new_values
    string ip_address
  }
```

`Transaction` pul tarixi, `Payment` to'lov hujjati, `SettlementShare` esa qarz. Qarz qoldig'i: `amount − paid_amount − reserved_amount`.
