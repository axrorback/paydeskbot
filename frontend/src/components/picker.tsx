import { ChevronDown, UserRoundSearch } from 'lucide-react'
import { useId, useState } from 'react'
import type { Params } from '../lib/api'
import { useList } from '../lib/queries'
import { Dialog } from './dialog'
import { SearchField } from './form'
import { ListView } from './list-view'
import { cx, Empty } from './ui'

/** Serverdan qidirib bitta yozuv tanlash. Ro'yxat uzun bo'lsa ham ishlaydi. */
export function Picker<T extends { id: number }>({
  label,
  path,
  params,
  text,
  selected,
  clearLabel,
  error,
  required,
  onSelect,
}: {
  label: string
  path: string
  params?: Params
  text: (item: T) => { title: string; meta?: string }
  selected: string
  clearLabel?: string
  error?: string
  required?: boolean
  onSelect: (item: T | null) => void
}) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const id = useId()
  const query = useList<T>(path, { ...params, search }, open)
  const choose = (item: T | null) => {
    onSelect(item)
    setOpen(false)
    setSearch('')
  }
  return (
    <div className="min-w-0">
      <span id={id} className="mb-1 block text-sm font-medium">
        {label}
        {!required && <span className="font-normal text-muted"> (ixtiyoriy)</span>}
      </span>
      <button
        type="button"
        aria-labelledby={id}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        className={cx(
          'flex min-h-11 w-full items-center justify-between gap-2 rounded-lg border bg-surface px-3 text-left text-base',
          error && 'border-bad',
        )}
      >
        <span className={cx('truncate', !selected && 'text-muted')}>{selected || 'Tanlang'}</span>
        <ChevronDown className="size-4 shrink-0 text-muted" />
      </button>
      {error && <p className="mt-1 text-sm text-bad">{error}</p>}
      {open && (
        <Dialog title={label} onClose={() => setOpen(false)}>
          <div className="space-y-3">
            <SearchField placeholder="Qidirish" onSearch={setSearch} />
            {clearLabel && (
              <button type="button" onClick={() => choose(null)} className="min-h-11 w-full rounded-lg border px-4 text-left">
                {clearLabel}
              </button>
            )}
            <ListView query={query} empty={<Empty icon={UserRoundSearch} title="Topilmadi" />}>
              {(item) => {
                const { title, meta } = text(item)
                return (
                  <li key={item.id}>
                    <button type="button" onClick={() => choose(item)} className="w-full px-4 py-3 text-left hover:bg-sunken">
                      <span className="block font-medium">{title}</span>
                      {meta && <span className="block text-sm text-muted">{meta}</span>}
                    </button>
                  </li>
                )
              }}
            </ListView>
          </div>
        </Dialog>
      )}
    </div>
  )
}
