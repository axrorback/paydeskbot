import { Download } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ConfirmDialog, Dialog } from '../components/dialog'
import { FileField, MoneyField, REQUIRED, SelectField, TextField, Toggle, useForm } from '../components/form'
import { Picker } from '../components/picker'
import { Amount, Badge, Button, Row, Skeleton } from '../components/ui'
import { api } from '../lib/api'
import { formatDate, formatMoney, today } from '../lib/format'
import { EXPENSE_CATEGORY, EXPENSE_STATUS, options } from '../lib/labels'
import { useAction, useDownload } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Expense, Service } from '../lib/types'

interface Values extends Record<string, unknown> {
  service: number | null
  service_title: string
  title: string
  category: string
  amount: string
  spent_on: string
  note: string
  receipt: File | null
  approve: boolean
}

export function NewExpenseDialog({ service, onClose }: { service?: Pick<Service, 'id' | 'title'>; onClose: () => void }) {
  const can = useCan()
  const form = useForm<Values>(
    {
      service: service?.id ?? null,
      service_title: service?.title ?? '',
      title: '',
      category: 'TRANSPORT',
      amount: '',
      spent_on: today(),
      note: '',
      receipt: null,
      approve: can('EXPENSES_APPROVE'),
    },
    (values) => ({
      service: values.service ? undefined : 'Xizmatni tanlang',
      title: values.title.trim() ? undefined : REQUIRED,
      amount: values.amount ? undefined : 'Summani kiriting',
      spent_on: values.spent_on ? undefined : REQUIRED,
    }),
  )
  const { values, bind, set } = form
  const save = useAction(
    (data: Values, key) => {
      const body = new FormData()
      body.set('service', String(data.service))
      body.set('title', data.title.trim())
      for (const name of ['category', 'amount', 'spent_on', 'note'] as const) body.set(name, data[name])
      body.set('approve', String(data.approve))
      if (data.receipt) body.set('receipt', data.receipt)
      return api.post<Expense>('/expenses/', body, key)
    },
    {
      success: values.approve ? 'Xarajat tasdiqlandi' : 'Xarajat tasdiqlashga yuborildi',
      onSuccess: onClose,
      onError: form.applyServerError,
    },
  )
  return (
    <Dialog title="Yangi xarajat" onClose={onClose}>
      <form onSubmit={form.submit((data) => save.mutate(data))} className="space-y-4" noValidate>
        {!service && (
          <Picker<Service>
            label="Xizmat"
            required
            path="/services/"
            params={{ status: ['CONFIRMED', 'IN_PROGRESS', 'COMPLETED'] }}
            text={(item) => ({ title: item.title, meta: `${formatDate(item.event_date)} · ${item.artist_name}` })}
            selected={values.service_title}
            error={form.errors.service}
            onSelect={(item) => {
              set('service', item?.id ?? null)
              set('service_title', item?.title ?? '')
            }}
          />
        )}
        <TextField label="Nima uchun" required maxLength={150} placeholder="Avtobus ijarasi" {...bind('title')} />
        <MoneyField label="Summa, UZS" required {...bind('amount')} />
        <div className="grid grid-cols-2 gap-3">
          <SelectField label="Kategoriya" required options={options(EXPENSE_CATEGORY)} {...bind('category')} />
          <TextField label="Sana" required type="date" max={today()} {...bind('spent_on')} />
        </div>
        <TextField label="Izoh" maxLength={1000} {...bind('note')} />
        <FileField
          label="Chek"
          hint="JPG, PNG, WEBP yoki PDF, 10 MB gacha"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          file={values.receipt}
          error={form.errors.receipt}
          onChange={(file) => set('receipt', file)}
        />
        {can('EXPENSES_APPROVE') && (
          <Toggle
            label="Darhol tasdiqlash"
            hint="Faqat tasdiqlangan xarajat hisob-kitobga kiradi."
            checked={values.approve}
            onChange={(approve) => set('approve', approve)}
          />
        )}
        <Button type="submit" busy={save.isPending} className="w-full">
          Xarajatni saqlash
        </Button>
      </form>
    </Dialog>
  )
}

/** Himoyalangan rasm: sessiya bilan yuklanadi va xotiradagi havola orqali ko'rsatiladi. */
export function SecureImage({ path, alt, className }: { path: string; alt: string; className?: string }) {
  const query = useQuery({ queryKey: ['blob', path], queryFn: () => api.blob(path), staleTime: 300_000 })
  const [url, setUrl] = useState('')
  const blob = query.data
  useEffect(() => {
    if (!blob?.type.startsWith('image/')) return
    const objectUrl = URL.createObjectURL(blob)
    // eslint-disable-next-line react-hooks/set-state-in-effect -- URL faqat shu yerda yaratiladi va tozalanadi
    setUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [blob])
  if (query.isPending) return <Skeleton rows={1} />
  return url ? <img src={url} alt={alt} className={className} /> : null
}

export function ExpenseDialog({ expense, onClose }: { expense: Expense; onClose: () => void }) {
  const can = useCan()
  const me = useMe()
  const download = useDownload()
  const [asking, setAsking] = useState<'reject' | 'cancel' | null>(null)
  const approve = useAction(() => api.post(`/expenses/${expense.id}/approve/`), {
    success: 'Xarajat tasdiqlandi',
    onSuccess: onClose,
  })
  const decide = useAction(
    ({ action, reason }: { action: string; reason: string }) => api.post(`/expenses/${expense.id}/${action}/`, { reason }),
    { success: 'Saqlandi', onSuccess: onClose },
  )
  if (asking)
    return (
      <ConfirmDialog
        title={asking === 'reject' ? 'Xarajatni rad etish' : 'Xarajatni bekor qilish'}
        text={`${expense.title}, ${formatMoney(expense.amount)}`}
        confirm={asking === 'reject' ? 'Rad etish' : 'Bekor qilish'}
        danger
        reason
        busy={decide.isPending}
        onConfirm={(reason) => decide.mutate({ action: asking, reason })}
        onClose={() => setAsking(null)}
      />
    )
  const pending = expense.status === 'PENDING'
  const canReview = can('EXPENSES_APPROVE')
  const canCancel =
    (pending && !canReview && expense.submitted_by === me.id) || (expense.status === 'APPROVED' && canReview)
  return (
    <Dialog title={expense.title} onClose={onClose}>
      <dl className="divide-y divide-line">
        <Row label="Summa" strong>
          <Amount value={expense.amount} />
        </Row>
        <Row label="Holati">
          <Badge {...EXPENSE_STATUS[expense.status]} />
        </Row>
        <Row label="Kategoriya">{EXPENSE_CATEGORY[expense.category]}</Row>
        <Row label="Xizmat">{expense.service_title}</Row>
        <Row label="Sana">{formatDate(expense.spent_on)}</Row>
        <Row label="Kiritdi">{expense.submitted_by_name}</Row>
        {expense.reviewed_by_name && <Row label="Ko'rib chiqdi">{expense.reviewed_by_name}</Row>}
        {expense.decision_reason && <Row label="Sabab">{expense.decision_reason}</Row>}
        {expense.note && <Row label="Izoh">{expense.note}</Row>}
      </dl>
      <div className="mt-4 space-y-2">
        {expense.has_receipt ? (
          <>
            <SecureImage
              path={`/expenses/${expense.id}/receipt/`}
              alt={`Chek: ${expense.title}`}
              className="max-h-80 w-full rounded-lg border object-contain"
            />
            <Button
              variant="secondary"
              className="w-full"
              busy={download.isPending}
              onClick={() => download.mutate({ kind: 'receipt', params: { expense: expense.id }, name: `chek-${expense.id}` })}
            >
              <Download className="size-4" /> Chekni yuklab olish
            </Button>
          </>
        ) : (
          <p className="text-sm text-muted">Chek biriktirilmagan.</p>
        )}
        {pending && canReview && (
          <div className="grid grid-cols-2 gap-2">
            <Button variant="danger" onClick={() => setAsking('reject')}>
              Rad etish
            </Button>
            <Button busy={approve.isPending} onClick={() => approve.mutate(undefined)}>
              Tasdiqlash
            </Button>
          </div>
        )}
        {canCancel && (
          <Button variant="danger" className="w-full" onClick={() => setAsking('cancel')}>
            Xarajatni bekor qilish
          </Button>
        )}
      </div>
    </Dialog>
  )
}
