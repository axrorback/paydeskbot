import { ChevronLeft, ChevronRight, LoaderCircle, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router'
import { formatAmount, isNegative } from '../lib/format'
import type { Tone } from '../lib/labels'

export const cx = (...parts: (string | false | null | undefined)[]): string => parts.filter(Boolean).join(' ')

const BUTTON = {
  primary: 'bg-accent text-accent-ink hover:opacity-90',
  secondary: 'border bg-surface hover:bg-sunken',
  danger: 'border border-bad/40 bg-surface text-bad hover:bg-bad-soft',
  quiet: 'text-accent hover:bg-accent-soft',
}
const BUTTON_BASE =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 text-center font-medium transition-colors disabled:opacity-50'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: keyof typeof BUTTON
  busy?: boolean
}

export function Button({ variant = 'primary', busy, disabled, className, children, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || busy}
      aria-busy={busy}
      className={cx(BUTTON_BASE, BUTTON[variant], className)}
    >
      {busy && <LoaderCircle className="size-4 animate-spin" />}
      {children}
    </button>
  )
}

export function LinkButton({
  to,
  variant = 'primary',
  className,
  children,
}: {
  to: string
  variant?: keyof typeof BUTTON
  className?: string
  children: ReactNode
}) {
  return (
    <Link to={to} className={cx(BUTTON_BASE, BUTTON[variant], className)}>
      {children}
    </Link>
  )
}

export function Page({
  title,
  subtitle,
  back,
  action,
  children,
}: {
  title: string
  subtitle?: ReactNode
  back?: string
  action?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="mx-auto w-full max-w-5xl space-y-4 px-4 py-4 lg:px-8 lg:py-7">
      {back && (
        <Link to={back} className="-ml-1 inline-flex items-center gap-0.5 py-1 text-muted hover:text-ink">
          <ChevronLeft className="size-4" /> Orqaga
        </Link>
      )}
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold text-balance break-words lg:text-2xl">{title}</h1>
          {subtitle && <div className="mt-0.5 text-muted">{subtitle}</div>}
        </div>
        {action}
      </header>
      {children}
    </div>
  )
}

export function Card({
  title,
  action,
  className,
  children,
}: {
  title?: string
  action?: ReactNode
  className?: string
  children: ReactNode
}) {
  return (
    <section className={cx('min-w-0 rounded-xl border bg-surface', className)}>
      {title && (
        <div className="flex min-h-12 items-center justify-between gap-3 px-4 pt-2">
          <h2 className="font-semibold">{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

const TONE: Record<Tone, string> = {
  neutral: 'bg-sunken text-muted',
  accent: 'bg-accent-soft text-accent',
  good: 'bg-good-soft text-good',
  warn: 'bg-warn-soft text-warn',
  bad: 'bg-bad-soft text-bad',
}

export function Badge({ label, tone }: { label: string; tone: Tone }) {
  return (
    <span className={cx('inline-block rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap', TONE[tone])}>
      {label}
    </span>
  )
}

export function Amount({ value, unit = true, className }: { value: string; unit?: boolean; className?: string }) {
  return (
    <span className={cx('money', isNegative(value) && 'text-bad', className)}>
      {formatAmount(value)}
      {unit && <span className="text-[0.8em] font-normal text-muted"> UZS</span>}
    </span>
  )
}

export function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="min-w-0 rounded-xl border bg-surface p-3.5">
      <div className="text-sm text-muted">{label}</div>
      <Amount value={value} className="mt-1 block text-lg font-semibold" />
      {hint && <div className="mt-0.5 text-sm text-muted">{hint}</div>}
    </div>
  )
}

export const StatGrid = ({ children }: { children: ReactNode }) => (
  <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">{children}</div>
)

export function Row({ label, strong, children }: { label: ReactNode; strong?: boolean; children: ReactNode }) {
  return (
    <div className={cx('flex items-baseline justify-between gap-4 py-2', strong && 'font-semibold')}>
      <dt className={cx('min-w-0', !strong && 'text-muted')}>{label}</dt>
      <dd className="min-w-0 text-right break-words">{children}</dd>
    </div>
  )
}

/** Ro'yxat qatori. Tor ekranda karta, keng ekranda jadval qatoridek ko'rinadi. */
export function ListItem({
  to,
  title,
  meta,
  side,
  leading,
  children,
}: {
  to?: string
  title: ReactNode
  meta?: ReactNode
  side?: ReactNode
  leading?: ReactNode
  children?: ReactNode
}) {
  const body = (
    <>
      {leading}
      <div className="min-w-0 flex-1">
        <div className="font-medium break-words">{title}</div>
        {meta && <div className="text-sm break-words text-muted">{meta}</div>}
      </div>
      {side && <div className="flex shrink-0 flex-col items-end gap-1 text-right">{side}</div>}
      {to && <ChevronRight className="size-4 shrink-0 text-muted" />}
    </>
  )
  const layout = 'flex items-center gap-3 px-4 py-3'
  return (
    <li>
      {to ? (
        <Link to={to} className={cx(layout, 'hover:bg-sunken')}>
          {body}
        </Link>
      ) : (
        <div className={layout}>{body}</div>
      )}
      {children && <div className="px-4 pb-3">{children}</div>}
    </li>
  )
}

export const List = ({ children }: { children: ReactNode }) => <ul className="divide-y divide-line">{children}</ul>

export function Empty({
  icon: Icon,
  title,
  text,
  action,
}: {
  icon: LucideIcon
  title: string
  text?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-1 px-6 py-10 text-center">
      <Icon className="mb-2 size-8 text-muted" strokeWidth={1.5} />
      <div className="font-medium">{title}</div>
      {text && <p className="max-w-sm text-muted">{text}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  )
}

export function Skeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Yuklanmoqda" className="space-y-3 p-4">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="h-10 animate-pulse rounded-lg bg-sunken" />
      ))}
    </div>
  )
}

export function ErrorState({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 px-6 py-10 text-center">
      <TriangleAlert className="size-8 text-bad" strokeWidth={1.5} />
      <p className="max-w-sm">{error.message}</p>
      <Button variant="secondary" onClick={retry}>
        Qayta urinish
      </Button>
    </div>
  )
}

/** So'rovning yuklanish va xato holatini bir xil ko'rsatadi. */
export function Async<T>({
  query,
  rows,
  children,
}: {
  query: { data: T | undefined; error: Error | null; refetch: () => unknown }
  rows?: number
  children: (data: T) => ReactNode
}) {
  if (query.data !== undefined) return children(query.data)
  if (query.error) return <ErrorState error={query.error} retry={() => void query.refetch()} />
  return <Skeleton rows={rows} />
}

export function Notice({ tone = 'warn', children }: { tone?: Tone; children: ReactNode }) {
  return <div className={cx('rounded-lg px-3.5 py-2.5 text-sm', TONE[tone])}>{children}</div>
}
