const MONTHS = [
  'yanvar',
  'fevral',
  'mart',
  'aprel',
  'may',
  'iyun',
  'iyul',
  'avgust',
  'sentabr',
  'oktabr',
  'noyabr',
  'dekabr',
]
const NBSP = '\u00a0'

/** "4320000.00" → "4 320 000". Satr ustida ishlaydi, shuning uchun aniqlik yo'qolmaydi. */
export function formatAmount(value: string): string {
  const negative = value.startsWith('-')
  const whole = value.replace(/^[-+]/, '').split('.')[0] ?? '0'
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP)
  return (negative && /[1-9]/.test(whole) ? '−' : '') + grouped
}

export const formatMoney = (value: string): string => `${formatAmount(value)}${NBSP}UZS`

/** Diagramma o'qi va tor joylar uchun: 4,3 mln. Faqat taxminiy ko'rsatish uchun. */
export function formatCompact(value: number): string {
  const size = Math.abs(value)
  const [divisor, unit] =
    size >= 1e9 ? [1e9, 'mlrd'] : size >= 1e6 ? [1e6, 'mln'] : size >= 1e3 ? [1e3, 'ming'] : [1, '']
  const text = (value / divisor).toFixed(1).replace(/\.0$/, '').replace('.', ',').replace('-', '−')
  return unit ? `${text}${NBSP}${unit}` : text
}

export const isZero = (value: string): boolean => !/[1-9]/.test(value)
export const isNegative = (value: string): boolean => value.startsWith('-') && !isZero(value)

/** "60.00" → "60%", "12.50" → "12,5%" */
export const formatPercent = (value: string): string => `${trimPercent(value).replace('.', ',')}%`
export const trimPercent = (value: string): string =>
  value.includes('.') ? value.replace(/0+$/, '').replace(/\.$/, '') : value

/** "2026-12-25" → "25-dekabr 2026" */
export function formatDate(value: string): string {
  const [year, month, day] = value.slice(0, 10).split('-').map(Number)
  return `${day}-${MONTHS[(month ?? 1) - 1]} ${year}`
}

export function formatDateTime(value: string): string {
  const date = new Date(value)
  const time = date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Tashkent' })
  return `${formatDate(toIso(date))}, ${time}`
}

export function formatPeriod(period: string, granularity: string): string {
  const [year, month, day] = period.split('-').map(Number)
  const name = (MONTHS[(month ?? 1) - 1] ?? '').slice(0, 3)
  if (granularity === 'year') return String(year)
  if (granularity === 'month') return `${name} ${year}`
  return `${day}-${name}`
}

/** Toshkent vaqti bo'yicha sana. */
export const toIso = (date: Date): string => date.toLocaleDateString('sv-SE', { timeZone: 'Asia/Tashkent' })
export const today = (): string => toIso(new Date())

/** 100 dan foizni ayiradi, faqat formadagi ikkinchi maydonni ko'rsatish uchun. */
export function complementPercent(value: string): string | null {
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(value)) return null
  const hundredths = 10000 - Math.round(Number(value) * 100)
  return hundredths < 0 ? null : trimPercent((hundredths / 100).toFixed(2))
}
