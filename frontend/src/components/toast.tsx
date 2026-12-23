import { CircleAlert, CircleCheck, X } from 'lucide-react'
import { createContext, use, useCallback, useState, type ReactNode } from 'react'

type Kind = 'good' | 'bad'
type Show = (text: string, kind: Kind) => void

const ToastContext = createContext<Show>(() => undefined)
export const useToast = (): Show => use(ToastContext)

const LIFETIME = { good: 3500, bad: 7000 }

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: string; text: string; kind: Kind }[]>([])
  const close = (id: string) => setItems((list) => list.filter((item) => item.id !== id))
  const show = useCallback<Show>((text, kind) => {
    const id = crypto.randomUUID()
    setItems((list) => [...list.slice(-2), { id, text, kind }])
    setTimeout(() => setItems((list) => list.filter((item) => item.id !== id)), LIFETIME[kind])
  }, [])

  return (
    <ToastContext value={show}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-3 top-[calc(0.75rem+env(safe-area-inset-top))] z-50 flex flex-col items-center gap-2"
      >
        {items.map(({ id, text, kind }) => (
          <div
            key={id}
            role={kind === 'bad' ? 'alert' : 'status'}
            className="pointer-events-auto flex w-full max-w-md items-start gap-2.5 rounded-xl border bg-surface p-3 shadow-lg"
          >
            {kind === 'good' ? (
              <CircleCheck className="mt-0.5 size-5 shrink-0 text-good" />
            ) : (
              <CircleAlert className="mt-0.5 size-5 shrink-0 text-bad" />
            )}
            <span className="min-w-0 flex-1 break-words">{text}</span>
            <button type="button" aria-label="Yopish" onClick={() => close(id)} className="-m-1 p-1 text-muted">
              <X className="size-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext>
  )
}
