import { useState } from 'react'
import { ConfirmDialog, Dialog } from '../components/dialog'
import { MoneyField, REQUIRED, SelectField, TextField, Toggle, useForm } from '../components/form'
import { Amount, Badge, Button, ListItem, Notice, Row } from '../components/ui'
import { api } from '../lib/api'
import { formatDate, formatMoney, isZero, today } from '../lib/format'
import { options, PAYMENT_METHOD, PAYMENT_STATUS } from '../lib/labels'
import { useAction } from '../lib/queries'
import { useCan } from '../lib/session'
import type { Payment, Share } from '../lib/types'

interface Values extends Record<string, unknown> {
  amount: string
  method: string
  paid_on: string
  note: string
  completed: boolean
}

const validate = (values: Values) => ({
  amount: values.amount ? undefined : 'Summani kiriting',
  paid_on: values.paid_on ? undefined : REQUIRED,
})

function PaymentForm({
  hint,
  submitLabel,
  busy,
  form,
  onSubmit,
  children,
}: {
  hint?: React.ReactNode
  submitLabel: string
  busy: boolean
  form: ReturnType<typeof useForm<Values>>
  onSubmit: (values: Values) => void
  children?: React.ReactNode
}) {
  const { bind } = form
  return (
    <form onSubmit={form.submit(onSubmit)} className="space-y-4" noValidate>
      <MoneyField label="Summa, UZS" required hint={hint} {...bind('amount')} />
      <div className="grid grid-cols-2 gap-3">
        <SelectField label="Usul" required options={options(PAYMENT_METHOD)} {...bind('method')} />
        <TextField label="Sana" required type="date" max={today()} {...bind('paid_on')} />
      </div>
      <TextField label="Izoh" maxLength={300} {...bind('note')} />
      {children}
      <Button type="submit" busy={busy} className="w-full">
        {submitLabel}
      </Button>
    </form>
  )
}

const initialValues = (amount = ''): Values => ({
  amount,
  method: 'CASH',
  paid_on: today(),
  note: '',
  completed: true,
})

export function ClientPaymentDialog({
  serviceId,
  kind,
  onClose,
}: {
  serviceId: number
  kind: 'income' | 'refund'
  onClose: () => void
}) {
  const isIncome = kind === 'income'
  const form = useForm<Values>(initialValues(), validate)
  const save = useAction(
    ({ amount, method, paid_on, note }: Values, key) =>
      api.post(`/services/${serviceId}/${kind}/`, { amount, method, paid_on, note }, key),
    {
      success: isIncome ? 'Tushum kiritildi' : 'Qaytarish kiritildi',
      onSuccess: onClose,
      onError: form.applyServerError,
    },
  )
  return (
    <Dialog title={isIncome ? 'Tushum kiritish' : 'Buyurtmachiga qaytarish'} onClose={onClose}>
      <PaymentForm
        form={form}
        busy={save.isPending}
        submitLabel={isIncome ? 'Tushumni saqlash' : 'Qaytarishni saqlash'}
        onSubmit={(values) => save.mutate(values)}
      />
    </Dialog>
  )
}

export function PayoutDialog({ share, onClose }: { share: Share; onClose: () => void }) {
  const form = useForm<Values>(initialValues(share.available.split('.')[0]), validate)
  const pay = useAction(
    ({ amount, method, paid_on, note, completed }: Values, key) =>
      api.post(`/shares/${share.id}/payouts/`, { amount, method, paid_on, note, completed }, key),
    { success: "To'lov qayd etildi", onSuccess: onClose, onError: form.applyServerError },
  )
  return (
    <Dialog title={`To'lov: ${share.recipient_name}`} onClose={onClose}>
      <dl className="mb-3 divide-y divide-line border-b pb-1">
        <Row label="Xizmat">{share.service_title}</Row>
        <Row label="Ulush">
          <Amount value={share.amount} />
        </Row>
        <Row label="To'langan">
          <Amount value={share.paid_amount} />
        </Row>
        {!isZero(share.reserved_amount) && (
          <Row label="Jarayonda">
            <Amount value={share.reserved_amount} />
          </Row>
        )}
      </dl>
      <PaymentForm
        form={form}
        busy={pay.isPending}
        submitLabel="To'lovni saqlash"
        hint={`Ko'pi bilan ${formatMoney(share.available)}. Qisman to'lash mumkin.`}
        onSubmit={(values) => pay.mutate(values)}
      >
        <Toggle
          label="Pul yetib bordi"
          hint="O'chirilsa to'lov «Jarayonda» turadi, keyin tasdiqlaysiz."
          checked={form.values.completed}
          onChange={(completed) => form.set('completed', completed)}
        />
      </PaymentForm>
    </Dialog>
  )
}

const KIND = { INCOME: 'Tushum', REFUND: 'Qaytarish', PAYOUT: "To'lov" }

/** To'lov hujjati qatori. Tuzatish faqat bekor qilish orqali, tahrirlash yo'q. */
export function PaymentItem({ payment, locked, showService }: { payment: Payment; locked?: boolean; showService?: boolean }) {
  const can = useCan()
  const [dialog, setDialog] = useState<'cancel' | 'fail' | null>(null)
  const close = () => setDialog(null)
  const confirm = useAction(() => api.post(`/payments/${payment.id}/confirm/`), { success: "To'lov tasdiqlandi" })
  const stop = useAction(
    ({ action, reason }: { action: string; reason: string }) => api.post(`/payments/${payment.id}/${action}/`, { reason }),
    { success: 'Saqlandi', onSuccess: close },
  )
  const isPayout = payment.kind === 'PAYOUT'
  const allowed = can(isPayout ? 'PAYOUTS_RECORD' : 'INCOME_RECORD') && !locked
  const pending = payment.status === 'PENDING'
  return (
    <ListItem
      title={payment.recipient_name ?? KIND[payment.kind]}
      meta={
        <>
          {formatDate(payment.paid_on)} · {PAYMENT_METHOD[payment.method]}
          {showService && ` · ${payment.service_title}`}
          {payment.note && ` · ${payment.note}`}
          {payment.status_reason && ` · Sabab: ${payment.status_reason}`}
        </>
      }
      side={
        <>
          <Amount
            value={payment.kind === 'REFUND' ? `-${payment.amount}` : payment.amount}
            unit={false}
            className={payment.status === 'CANCELLED' || payment.status === 'FAILED' ? 'line-through opacity-60' : 'font-medium'}
          />
          {payment.status !== 'PAID' && <Badge {...PAYMENT_STATUS[payment.status]} />}
          {allowed && payment.status === 'PAID' && (
            <button type="button" onClick={() => setDialog('cancel')} className="-my-1 py-1 text-sm text-bad hover:underline">
              Bekor qilish
            </button>
          )}
        </>
      }
    >
      {allowed && pending && (
        <div className="flex gap-2">
          <Button className="flex-1" busy={confirm.isPending} onClick={() => confirm.mutate(undefined)}>
            Yetib bordi
          </Button>
          <Button variant="danger" className="flex-1" onClick={() => setDialog('fail')}>
            O'tmadi
          </Button>
        </div>
      )}
      {dialog && (
        <ConfirmDialog
          title={dialog === 'cancel' ? "To'lovni bekor qilish" : "To'lov o'tmadi"}
          text={
            dialog === 'cancel'
              ? `${formatMoney(payment.amount)} yozuvi bekor qilinadi. Asl yozuv tarixda qoladi va unga teskari yozuv qo'shiladi.`
              : `${formatMoney(payment.amount)} yana to'lanmagan qoldiqqa qaytadi.`
          }
          confirm={dialog === 'cancel' ? 'Bekor qilish' : "O'tmadi deb belgilash"}
          danger
          reason
          busy={stop.isPending}
          onConfirm={(reason) => stop.mutate({ action: dialog, reason })}
          onClose={close}
        />
      )}
    </ListItem>
  )
}

export function ShareProgress({ share }: { share: Share }) {
  // Faqat chiziq uzunligi uchun, summa sifatida ko'rsatilmaydi.
  const percent = Number(share.amount) ? (Number(share.paid_amount) / Number(share.amount)) * 100 : 0
  return (
    <div className="h-1.5 overflow-hidden rounded-full bg-sunken" aria-hidden>
      <div className="h-full rounded-full bg-accent" style={{ width: `${percent}%` }} />
    </div>
  )
}

export const LossNotice = () => (
  <Notice>Sof foyda nol yoki manfiy, shuning uchun komissiya va ulushlar hisoblanmaydi.</Notice>
)
