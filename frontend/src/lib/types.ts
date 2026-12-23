/** Pul va foizlar API dan satr ko'rinishida keladi. Ular bilan hisob-kitob qilinmaydi, faqat ko'rsatiladi. */
export type Money = string

export type Role = 'ADMIN' | 'PRODUCER' | 'ARTIST'
export type ServiceStatus =
  | 'DRAFT'
  | 'CONFIRMED'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'SETTLEMENT_PENDING'
  | 'SETTLED'
export type ServiceType = 'WEDDING' | 'BIRROV' | 'CONCERT' | 'PRIVATE_EVENT' | 'OTHER'
export type ExpenseStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED'
export type ExpenseCategory =
  | 'TRANSPORT'
  | 'FOOD'
  | 'MUSICIANS'
  | 'EQUIPMENT'
  | 'HOTEL'
  | 'ADVERTISING'
  | 'OTHER'
export type PayStatus = 'PENDING' | 'PARTIAL' | 'PAID' | 'FAILED' | 'CANCELLED'
export type PaymentMethod = 'CASH' | 'CARD' | 'BANK_TRANSFER' | 'OTHER'
export type RecipientType = 'ARTIST' | 'PRODUCER'
export type Transition = 'confirm' | 'start' | 'complete' | 'submit_settlement' | 'reopen' | 'cancel'
export type SecondFactor = 'none' | 'setup' | 'verify'

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface Me {
  id: number
  full_name: string
  role: Role
  phone: string
  telegram_id: number | null
  telegram_username: string
  telegram_notifications: boolean
  capabilities: string[]
  two_factor_enabled: boolean
}

export interface User {
  id: number
  full_name: string
  role: Role
  phone: string
  telegram_id: number | null
  telegram_username: string
  is_active: boolean
  capabilities: string[]
}

interface Balance {
  gross_income: Money
  approved_expenses: Money
  net_profit: Money
  /** Produserga san'atkorning shaxsiy hisobi berilmaydi. */
  earned?: Money
  paid?: Money
  outstanding?: Money
}

export interface Artist extends Balance {
  id: number
  full_name: string
  phone: string
  telegram_id?: number | null
  is_active: boolean
  has_photo: boolean
  producer: number | null
  producer_name: string | null
  default_percentage: string | null
}

export interface Producer extends Balance {
  id: number
  full_name: string
  phone: string
  telegram_id: number | null
  is_active: boolean
  default_percentage: string | null
  artist_count: number
}

export interface Service {
  id: number
  title: string
  service_type: ServiceType
  status: ServiceStatus
  artist: number
  artist_name: string
  producer: number | null
  producer_name: string | null
  client_name: string
  event_date: string
  location: string
  agreed_amount: Money
  received_amount: Money
  expense_amount: Money
  net_profit: Money
  payment_status: PayStatus
  admin_percentage?: string
  artist_percentage: string
  producer_percentage?: string
}

export interface ServiceDetail extends Service {
  client_phone: string
  notes: string
  cancel_reason: string
  attachments: { id: number; name: string; created_at: string }[]
  transitions: Transition[]
}

export interface Expense {
  id: number
  service: number
  service_title: string
  artist_name: string
  title: string
  category: ExpenseCategory
  amount: Money
  spent_on: string
  note: string
  has_receipt: boolean
  status: ExpenseStatus
  submitted_by: number
  submitted_by_name: string
  reviewed_by_name: string | null
  decision_reason: string
}

export interface Share {
  id: number
  recipient_type: RecipientType
  recipient_name: string
  service: number
  service_title: string
  event_date: string
  amount: Money
  paid_amount: Money
  reserved_amount: Money
  remaining: Money
  available: Money
  status: PayStatus
}

export interface Payment {
  id: number
  kind: 'INCOME' | 'REFUND' | 'PAYOUT'
  status: PayStatus
  service: number
  service_title: string
  share: number | null
  recipient_name: string | null
  amount: Money
  method: PaymentMethod
  paid_on: string
  note: string
  status_reason: string
}

export interface Transaction {
  id: number
  type: string
  bucket: string
  amount: Money
  service: number
  service_title: string
  artist_name: string
  recipient_name: string | null
  reversal_of: number | null
  occurred_on: string
  note: string
}

export interface Terms {
  admin_percentage: string
  artist_percentage: string
  producer_percentage: string
}

export interface SplitResult {
  gross_income: Money
  approved_expenses: Money
  net_profit: Money
  admin_commission: Money
  distributable_profit: Money
  artist_share: Money
  producer_share: Money
}

export interface SettlementPreview extends SplitResult, Terms {
  is_distributable: boolean
  pending_expenses: number
  unpaid_by_client: Money
  fingerprint: string
}

export interface Adjustment {
  id: number
  gross_delta: Money
  expense_delta: Money
  commission_delta: Money
  artist_delta: Money
  producer_delta: Money
  reason: string
  created_at: string
  created_by: string
}

export interface Settlement extends Pick<SplitResult, 'gross_income' | 'approved_expenses' | 'net_profit'> {
  id: number
  revision: number
  approved_at: string
  shares: Share[]
  /** Quyidagilar faqat administratorga keladi. */
  admin_percentage?: string
  artist_percentage?: string
  producer_percentage?: string
  admin_commission?: Money
  distributable_profit?: Money
  current_commission?: Money
  approved_by?: string
  reversal_reason?: string
  adjustments?: Adjustment[]
}

export interface SettlementState {
  settlement: Settlement | null
  preview: SettlementPreview | null
  history: Settlement[]
}

export interface SeriesPoint {
  period: string
  income: Money
  expenses: Money
  net: Money
}

export interface NamedTotals {
  id: number
  name: string
  income: Money
  expenses: Money
  net: Money
  services: number
}

export interface TypeTotals {
  type: ServiceType
  name: string
  income: Money
  services: number
}

export interface Totals {
  gross_income: Money
  approved_expenses: Money
  net_profit: Money
  earned: Money
  paid: Money
  outstanding: Money
  admin_commission?: Money
  artist_total?: Money
  producer_total?: Money
}

export interface Dashboard {
  totals: Totals
  today_income: Money
  month_income: Money
  monthly: SeriesPoint[]
  by_type: TypeTotals[]
  recent_services: Service[]
  recent_transactions: Transaction[]
  top_artists?: NamedTotals[]
  pending_expenses?: number
  awaiting_settlement?: number
}

export interface Report {
  granularity: string
  summary: Totals
  series: SeriesPoint[]
  by_artist: NamedTotals[]
  by_producer?: NamedTotals[]
  by_type: TypeTotals[]
  by_category: { category: ExpenseCategory; name: string; amount: Money; count: number }[]
  services: { total: number; agreed_amount: Money; by_status: { status: ServiceStatus; name: string; count: number }[] }
  unpaid: {
    share: number
    recipient: string
    recipient_type: RecipientType
    service: string
    amount: Money
    paid: Money
    remaining: Money
  }[]
}

export interface Notification {
  id: number
  kind: string
  text: string
  service: number | null
  created_at: string
  read_at: string | null
}

export interface AuditEntry {
  id: number
  user_name: string
  action: string
  object_type: string
  object_id: string
  old_values: Record<string, unknown>
  new_values: Record<string, unknown>
  ip_address: string | null
  channel: string
  created_at: string
}
