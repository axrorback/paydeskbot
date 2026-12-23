import type {
  ExpenseCategory,
  ExpenseStatus,
  PaymentMethod,
  PayStatus,
  RecipientType,
  Role,
  ServiceStatus,
  ServiceType,
} from './types'

export type Tone = 'neutral' | 'accent' | 'good' | 'warn' | 'bad'
type Labelled<K extends string> = Record<K, { label: string; tone: Tone }>

export const ROLE: Record<Role, string> = { ADMIN: 'Administrator', PRODUCER: 'Produser', ARTIST: "San'atkor" }

export const SERVICE_TYPE: Record<ServiceType, string> = {
  WEDDING: "To'y",
  BIRROV: 'Birrov',
  CONCERT: 'Konsert',
  PRIVATE_EVENT: 'Xususiy tadbir',
  OTHER: 'Boshqa',
}

export const SERVICE_STATUS: Labelled<ServiceStatus> = {
  DRAFT: { label: 'Qoralama', tone: 'neutral' },
  CONFIRMED: { label: 'Tasdiqlangan', tone: 'accent' },
  IN_PROGRESS: { label: 'Jarayonda', tone: 'accent' },
  COMPLETED: { label: 'Yakunlangan', tone: 'accent' },
  CANCELLED: { label: 'Bekor qilingan', tone: 'bad' },
  SETTLEMENT_PENDING: { label: 'Hisob-kitob kutilmoqda', tone: 'warn' },
  SETTLED: { label: 'Hisob-kitob qilingan', tone: 'good' },
}

export const EXPENSE_CATEGORY: Record<ExpenseCategory, string> = {
  TRANSPORT: 'Transport',
  FOOD: 'Ovqatlanish',
  MUSICIANS: 'Musiqachilar',
  EQUIPMENT: 'Texnika',
  HOTEL: 'Mehmonxona',
  ADVERTISING: 'Reklama',
  OTHER: 'Boshqa',
}

export const EXPENSE_STATUS: Labelled<ExpenseStatus> = {
  PENDING: { label: 'Kutilmoqda', tone: 'warn' },
  APPROVED: { label: 'Tasdiqlangan', tone: 'good' },
  REJECTED: { label: 'Rad etilgan', tone: 'bad' },
  CANCELLED: { label: 'Bekor qilingan', tone: 'neutral' },
}

/** Buyurtmachi to'lovi va ulushlar holati. */
export const PAY_STATUS: Labelled<PayStatus> = {
  PENDING: { label: "To'lanmagan", tone: 'warn' },
  PARTIAL: { label: 'Qisman', tone: 'warn' },
  PAID: { label: "To'langan", tone: 'good' },
  FAILED: { label: "O'tmadi", tone: 'bad' },
  CANCELLED: { label: 'Bekor qilingan', tone: 'neutral' },
}

/** Alohida to'lov hujjati holati: bu yerda PENDING "jarayonda" degani. */
export const PAYMENT_STATUS: Labelled<PayStatus> = {
  ...PAY_STATUS,
  PENDING: { label: 'Jarayonda', tone: 'warn' },
}

export const PAYMENT_METHOD: Record<PaymentMethod, string> = {
  CASH: 'Naqd',
  CARD: 'Karta',
  BANK_TRANSFER: "Bank o'tkazmasi",
  OTHER: 'Boshqa',
}

export const RECIPIENT: Record<RecipientType, string> = { ARTIST: "San'atkor", PRODUCER: 'Produser' }

export const TRANSACTION_TYPE: Record<string, string> = {
  INCOME: 'Tushum',
  EXPENSE: 'Xarajat',
  ADMIN_COMMISSION: 'Komissiya',
  ARTIST_PAYOUT: "San'atkorga to'lov",
  PRODUCER_PAYOUT: "Produserga to'lov",
  ADJUSTMENT: 'Tuzatish',
  REFUND: 'Qaytarish',
}

export const AUDIT_ACTION: Record<string, string> = {
  'auth.login': 'Tizimga kirdi',
  'auth.2fa_enabled': 'Ikki bosqichli tasdiqlashni yoqdi',
  'auth.2fa_locked': "Kod kiritish vaqtincha to'xtatildi",
  'auth.2fa_reset': 'Ikki bosqichli tasdiqlash qayta sozlandi',
  'user.created': "Foydalanuvchi qo'shdi",
  'user.updated': "Foydalanuvchini o'zgartirdi",
  'user.invited': 'Taklif havolasi yaratdi',
  'user.telegram_linked': "Telegram hisobini bog'ladi",
  'artist.created': "San'atkor qo'shdi",
  'artist.updated': "San'atkor kelishuvini o'zgartirdi",
  'artist.photo_changed': "San'atkor rasmini almashtirdi",
  'producer.created': "Produser qo'shdi",
  'producer.updated': "Produser kelishuvini o'zgartirdi",
  'settings.updated': "Standart foizlarni o'zgartirdi",
  'service.created': 'Xizmat yaratdi',
  'service.updated': "Xizmatni o'zgartirdi",
  'service.confirm': 'Xizmatni tasdiqladi',
  'service.start': 'Xizmatni boshladi',
  'service.complete': 'Xizmatni yakunladi',
  'service.submit_settlement': 'Hisob-kitobga yubordi',
  'service.reopen': 'Hisob-kitobdan qaytardi',
  'service.cancel': 'Xizmatni bekor qildi',
  'service.file_added': 'Fayl biriktirdi',
  'expense.submitted': 'Xarajat kiritdi',
  'expense.approved': 'Xarajatni tasdiqladi',
  'expense.rejected': 'Xarajatni rad etdi',
  'expense.cancelled': 'Xarajatni bekor qildi',
  'payment.income': 'Tushum kiritdi',
  'payment.refund': 'Qaytarish kiritdi',
  'payment.payout': "To'lov kiritdi",
  'payment.paid': "To'lovni tasdiqladi",
  'payment.failed': "To'lov o'tmaganini belgiladi",
  'payment.cancelled': "To'lovni bekor qildi",
  'settlement.approved': 'Hisob-kitobni tasdiqladi',
  'settlement.adjusted': 'Hisob-kitobga tuzatish kiritdi',
  'settlement.reversed': 'Hisob-kitobni bekor qildi',
}

export const options = <K extends string>(labels: Record<K, string>): { value: K; label: string }[] =>
  (Object.keys(labels) as K[]).map((value) => ({ value, label: labels[value] }))

export const statusOptions = <K extends string>(labels: Labelled<K>): { value: K; label: string }[] =>
  (Object.keys(labels) as K[]).map((value) => ({ value, label: labels[value].label }))
