import { Search } from 'lucide-react'
import { useId, useState, type FormEvent, type HTMLInputTypeAttribute, type ReactNode } from 'react'
import type { ApiError } from '../lib/api'
import { formatAmount } from '../lib/format'
import { cx } from './ui'

const CONTROL =
  'min-h-11 w-full rounded-lg border bg-surface px-3 text-base text-ink placeholder:text-muted/70 aria-invalid:border-bad'

interface FieldProps {
  label: string
  error?: string
  hint?: ReactNode
  required?: boolean
}

function Field({ label, error, hint, required, id, children }: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
        {!required && <span className="font-normal text-muted"> (ixtiyoriy)</span>}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="mt-1 text-sm text-bad">
          {error}
        </p>
      ) : (
        hint && <div className="mt-1 text-sm text-muted">{hint}</div>
      )}
    </div>
  )
}

interface TextProps extends FieldProps {
  value: string
  onChange: (value: string) => void
  type?: HTMLInputTypeAttribute
  placeholder?: string
  maxLength?: number
  max?: string
  inputMode?: 'text' | 'numeric' | 'decimal' | 'tel'
  autoComplete?: string
}

export function TextField({ label, error, hint, required, value, onChange, ...input }: TextProps) {
  const id = useId()
  return (
    <Field {...{ label, error, hint, required, id }}>
      <input
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        className={CONTROL}
        {...input}
      />
    </Field>
  )
}

/** Qiymat faqat raqamlardan iborat satr, ekranda esa guruhlangan: 2 000 000. */
export function MoneyField({ value, onChange, ...rest }: Omit<TextProps, 'type' | 'inputMode'>) {
  return (
    <TextField
      {...rest}
      value={value && formatAmount(value)}
      onChange={(text) => onChange(text.replace(/\D/g, '').replace(/^0+/, '').slice(0, 12))}
      inputMode="numeric"
      autoComplete="off"
      placeholder="0"
    />
  )
}

export function PercentField({ value, onChange, ...rest }: Omit<TextProps, 'type' | 'inputMode'>) {
  return (
    <TextField
      {...rest}
      value={value}
      onChange={(text) => onChange(text.replace(',', '.').replace(/[^\d.]/g, '').slice(0, 6))}
      inputMode="decimal"
      autoComplete="off"
    />
  )
}

export function TextArea({
  label,
  error,
  hint,
  required,
  value,
  onChange,
  rows = 3,
  maxLength,
}: FieldProps & { value: string; onChange: (value: string) => void; rows?: number; maxLength?: number }) {
  const id = useId()
  return (
    <Field {...{ label, error, hint, required, id }}>
      <textarea
        id={id}
        rows={rows}
        maxLength={maxLength}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(error)}
        className={cx(CONTROL, 'py-2.5')}
      />
    </Field>
  )
}

export interface Option {
  value: string
  label: string
}

export function SelectField({
  label,
  error,
  hint,
  required,
  value,
  onChange,
  options,
  placeholder,
}: FieldProps & { value: string; onChange: (value: string) => void; options: Option[]; placeholder?: string }) {
  const id = useId()
  return (
    <Field {...{ label, error, hint, required, id }}>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(error)}
        className={CONTROL}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Field>
  )
}

export function FileField({
  label,
  error,
  hint,
  accept,
  file,
  onChange,
}: FieldProps & { accept: string; file: File | null; onChange: (file: File | null) => void }) {
  const id = useId()
  return (
    <Field {...{ label, error, hint, id }}>
      <input
        id={id}
        type="file"
        accept={accept}
        onChange={(event) => onChange(event.target.files?.[0] ?? null)}
        className={cx(
          CONTROL,
          'py-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-sunken file:px-3 file:py-1.5 file:text-ink',
        )}
      />
      {file && <p className="mt-1 text-sm break-all text-muted">{file.name}</p>}
    </Field>
  )
}

export function Toggle({
  label,
  hint,
  checked,
  onChange,
  disabled,
}: {
  label: string
  hint?: string
  checked: boolean
  onChange: (checked: boolean) => void
  disabled?: boolean
}) {
  return (
    <label className={cx('flex min-h-11 items-center justify-between gap-4 py-1.5', disabled && 'opacity-60')}>
      <span className="min-w-0">
        <span className="block">{label}</span>
        {hint && <span className="block text-sm text-muted">{hint}</span>}
      </span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="relative h-6 w-10 shrink-0 cursor-pointer appearance-none rounded-full bg-muted/40 transition-colors before:absolute before:top-0.5 before:left-0.5 before:size-5 before:rounded-full before:bg-white before:transition-transform checked:bg-accent checked:before:translate-x-4"
      />
    </label>
  )
}

export function SearchField({ onSearch, placeholder }: { onSearch: (text: string) => void; placeholder: string }) {
  const [text, setText] = useState('')
  const [timer, setTimer] = useState<ReturnType<typeof setTimeout>>()
  return (
    <div className="relative min-w-0 flex-1 basis-56">
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
      <input
        type="search"
        aria-label={placeholder}
        placeholder={placeholder}
        value={text}
        onChange={(event) => {
          const value = event.target.value
          setText(value)
          clearTimeout(timer)
          setTimer(setTimeout(() => onSearch(value.trim()), 300))
        }}
        className={cx(CONTROL, 'pl-9')}
      />
    </div>
  )
}

/** Yonma-yon tugmalar: bir nechta variantdan bittasi. */
export function Segments({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: Option[]
}) {
  return (
    <div role="group" aria-label={label} className="-mx-4 flex gap-1.5 overflow-x-auto px-4 [scrollbar-width:none]">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={cx(
            'min-h-9 shrink-0 rounded-full border px-3.5 text-sm font-medium whitespace-nowrap',
            option.value === value ? 'border-accent bg-accent text-accent-ink' : 'bg-surface text-muted hover:text-ink',
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

export function DateRange({
  from,
  to,
  onChange,
}: {
  from: string
  to: string
  onChange: (range: { from: string; to: string }) => void
}) {
  return (
    <div className="flex min-w-0 flex-1 basis-64 items-center gap-2">
      <input
        type="date"
        aria-label="Boshlanish sanasi"
        value={from}
        max={to || undefined}
        onChange={(event) => onChange({ from: event.target.value, to })}
        className={cx(CONTROL, 'min-w-0')}
      />
      <span className="text-muted">–</span>
      <input
        type="date"
        aria-label="Tugash sanasi"
        value={to}
        min={from || undefined}
        onChange={(event) => onChange({ from, to: event.target.value })}
        className={cx(CONTROL, 'min-w-0')}
      />
    </div>
  )
}

/** Forma holati: qiymatlar, mahalliy tekshiruv va serverdan kelgan maydon xatolari bitta joyda. */
export function useForm<T extends Record<string, unknown>>(initial: T, validate: (values: T) => Partial<Record<keyof T, string>>) {
  const [values, setValues] = useState(initial)
  const [errors, setErrors] = useState<Partial<Record<keyof T, string>>>({})

  const set = <K extends keyof T>(name: K, value: T[K]): void => {
    setValues((current) => ({ ...current, [name]: value }))
    setErrors((current) => ({ ...current, [name]: undefined }))
  }
  const bind = <K extends keyof T>(name: K) => ({
    value: values[name],
    onChange: (value: T[K]) => set(name, value),
    error: errors[name],
  })
  const submit = (send: (values: T) => void) => (event: FormEvent) => {
    event.preventDefault()
    const found = validate(values)
    setErrors(found)
    if (!Object.values(found).some(Boolean)) send(values)
  }
  /** Server xatosi formadagi maydonga tegishli bo'lsa true qaytaradi. */
  const applyServerError = (error: ApiError): boolean => {
    const known = Object.entries(error.fields).filter(([name]) => name in values)
    setErrors(Object.fromEntries(known) as Partial<Record<keyof T, string>>)
    return known.length > 0
  }
  return { values, errors, set, bind, submit, applyServerError }
}

export const REQUIRED = "Bu maydonni to'ldiring"
