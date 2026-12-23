import { X } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { TextArea } from './form'
import { Button } from './ui'

/** Mobil ekranda pastdan chiqadigan varaq, kattasida markazdagi oyna. Fokus va Esc ni brauzer boshqaradi. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog?.open) dialog?.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => event.target === ref.current && onClose()}
      className="mt-auto max-h-[92dvh] w-full max-w-full overflow-hidden rounded-t-2xl bg-surface sm:m-auto sm:max-w-md sm:rounded-2xl"
    >
      <div className="flex max-h-[92dvh] flex-col">
        <div className="flex items-center justify-between gap-3 border-b px-4 py-3">
          <h2 className="font-semibold">{title}</h2>
          <button type="button" aria-label="Yopish" onClick={onClose} className="-m-2 p-2 text-muted hover:text-ink">
            <X className="size-5" />
          </button>
        </div>
        <div className="overflow-y-auto p-4 pb-[calc(1rem+env(safe-area-inset-bottom))]">{children}</div>
      </div>
    </dialog>
  )
}

export function ConfirmDialog({
  title,
  text,
  confirm,
  danger,
  reason: needsReason,
  busy,
  onConfirm,
  onClose,
}: {
  title: string
  text: ReactNode
  confirm: string
  danger?: boolean
  /** Bekor qilish va rad etishda sabab audit jurnaliga yoziladi. */
  reason?: boolean
  busy: boolean
  onConfirm: (reason: string) => void
  onClose: () => void
}) {
  const [reason, setReason] = useState('')
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="space-y-4">
        <div className="text-muted">{text}</div>
        {needsReason && (
          <TextArea label="Sabab" value={reason} onChange={setReason} maxLength={300} rows={2} required />
        )}
        <div className="grid grid-cols-2 gap-2">
          <Button variant="secondary" onClick={onClose}>
            Ortga
          </Button>
          <Button
            variant={danger ? 'danger' : 'primary'}
            busy={busy}
            disabled={needsReason && reason.trim().length < 3}
            onClick={() => onConfirm(reason.trim())}
          >
            {confirm}
          </Button>
        </div>
      </div>
    </Dialog>
  )
}
