import { Download, FileText, HandCoins, Paperclip, Pencil, Plus, ReceiptText } from 'lucide-react'
import { useRef, useState, type ReactNode } from 'react'
import { useParams } from 'react-router'
import { ConfirmDialog, Dialog } from '../components/dialog'
import { MoneyField, Segments, TextArea, useForm } from '../components/form'
import { ExpenseItem } from '../components/items'
import { ListView } from '../components/list-view'
import { Amount, Async, Badge, Button, Card, Empty, LinkButton, List, ListItem, Notice, Page, Row } from '../components/ui'
import { api } from '../lib/api'
import { formatDate, formatDateTime, formatMoney, formatPercent, isZero } from '../lib/format'
import { PAY_STATUS, RECIPIENT, SERVICE_STATUS, SERVICE_TYPE } from '../lib/labels'
import { useAction, useDownload, useGet, useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type {
  Adjustment,
  Expense,
  Payment,
  Service,
  ServiceDetail,
  Settlement,
  SettlementPreview,
  SettlementState,
  Share,
  Terms,
  Transition,
} from '../lib/types'
import { ExpenseDialog, NewExpenseDialog } from './expense-dialogs'
import { ClientPaymentDialog, LossNotice, PaymentItem, PayoutDialog, ShareProgress } from './money-dialogs'

const OPEN = ['CONFIRMED', 'IN_PROGRESS', 'COMPLETED']

const STEP: Record<Exclude<Transition, 'cancel'>, { label: string; title: string; text: string }> = {
  confirm: {
    label: 'Tasdiqlash',
    title: 'Xizmatni tasdiqlash',
    text: "San'atkor va produser xizmatni ko'radi va xabar oladi.",
  },
  start: { label: 'Boshlandi', title: 'Xizmat boshlandi', text: 'Xizmat «Jarayonda» holatiga o\'tadi.' },
  complete: {
    label: 'Yakunlash',
    title: 'Xizmatni yakunlash',
    text: "Tadbir o'tdi deb belgilanadi. Tushum va xarajatlarni yana kiritish mumkin.",
  },
  submit_settlement: {
    label: 'Hisob-kitobga yuborish',
    title: 'Hisob-kitobga yuborish',
    text: "Tushum va xarajatlar qulflanadi. Keyin hisobni ko'rib, tasdiqlaysiz.",
  },
  reopen: {
    label: 'Ortga qaytarish',
    title: 'Hisob-kitobdan qaytarish',
    text: "Xizmat «Yakunlangan» holatiga qaytadi va raqamlarni o'zgartirish mumkin bo'ladi.",
  },
}

function Actions({ service, preview }: { service: ServiceDetail; preview: SettlementPreview | null }) {
  const can = useCan()
  const [asking, setAsking] = useState<Transition | 'approve' | null>(null)
  const close = () => setAsking(null)
  const move = useAction(
    ({ action, reason }: { action: Transition; reason: string }) =>
      api.post(`/services/${service.id}/transition/`, { action, reason }),
    { success: "Holat o'zgardi", onSuccess: close },
  )
  const approve = useAction(
    () => api.post(`/services/${service.id}/settlement/approve/`, { fingerprint: preview?.fingerprint }),
    { success: 'Hisob-kitob tasdiqlandi', onSuccess: close },
  )
  const allowed = service.transitions.filter((name) => can(name === 'reopen' ? 'SETTLEMENTS_APPROVE' : 'SERVICES_MANAGE'))
  const forward = allowed.filter((name): name is Exclude<Transition, 'cancel'> => name !== 'cancel' && name !== 'reopen')
  const canApprove = service.status === 'SETTLEMENT_PENDING' && can('SETTLEMENTS_APPROVE') && preview !== null
  // Tasdiqlangan xizmatni bir yo'la yakunlash ham mumkin, lekin asosiy tugma bitta bo'lib qoladi.
  const main = forward.at(-1)
  if (!allowed.length && !canApprove) return null
  return (
    <div className="flex flex-wrap gap-2">
      {canApprove && (
        <Button className="flex-1 sm:flex-none" onClick={() => setAsking('approve')}>
          Hisob-kitobni tasdiqlash
        </Button>
      )}
      {forward.toReversed().map((name) => (
        <Button
          key={name}
          variant={name === main ? 'primary' : 'secondary'}
          className="flex-1 sm:flex-none"
          onClick={() => setAsking(name)}
        >
          {STEP[name].label}
        </Button>
      ))}
      {allowed.includes('reopen') && (
        <Button variant="secondary" className="flex-1 sm:flex-none" onClick={() => setAsking('reopen')}>
          {STEP.reopen.label}
        </Button>
      )}
      {allowed.includes('cancel') && (
        <Button variant="danger" className="flex-1 sm:flex-none" onClick={() => setAsking('cancel')}>
          Bekor qilish
        </Button>
      )}

      {asking === 'approve' && preview && (
        <ConfirmDialog
          title="Hisob-kitobni tasdiqlash"
          text={
            <div className="space-y-3">
              <p>Tasdiqlangach raqamlar oddiy tahrir bilan o'zgarmaydi. Tuzatish alohida amal bilan kiritiladi.</p>
              <dl className="divide-y divide-line text-ink">
                <Row label="Sof foyda">
                  <Amount value={preview.net_profit} />
                </Row>
                <Row label="Komissiya">
                  <Amount value={preview.admin_commission} />
                </Row>
                <Row label={service.artist_name}>
                  <Amount value={preview.artist_share} />
                </Row>
                {service.producer_name && (
                  <Row label={service.producer_name}>
                    <Amount value={preview.producer_share} />
                  </Row>
                )}
              </dl>
            </div>
          }
          confirm="Tasdiqlash"
          busy={approve.isPending}
          onConfirm={() => approve.mutate(undefined)}
          onClose={close}
        />
      )}
      {asking === 'cancel' && (
        <ConfirmDialog
          title="Xizmatni bekor qilish"
          text="Bu amalni ortga qaytarib bo'lmaydi. Tushgan pul bo'lsa avval qaytarilganini kiriting."
          confirm="Xizmatni bekor qilish"
          danger
          reason
          busy={move.isPending}
          onConfirm={(reason) => move.mutate({ action: 'cancel', reason })}
          onClose={close}
        />
      )}
      {asking && asking !== 'approve' && asking !== 'cancel' && (
        <ConfirmDialog
          title={STEP[asking].title}
          text={STEP[asking].text}
          confirm={STEP[asking].label}
          busy={move.isPending}
          onConfirm={() => move.mutate({ action: asking, reason: '' })}
          onClose={close}
        />
      )}
    </div>
  )
}

/** Hisob varag'i: tushumdan ulushgacha bo'lgan yo'l. Barcha raqamlar serverdan tayyor keladi. */
function Statement({ data, service }: { data: SettlementPreview | (Settlement & Partial<Terms>); service: Service }) {
  const full = data.admin_commission !== undefined && data.admin_percentage !== undefined
  return (
    <dl className="px-4 pb-3">
      <Row label="Tushum">
        <Amount value={data.gross_income} />
      </Row>
      <Row label="Tasdiqlangan xarajatlar">
        <span className="money">− <Amount value={data.approved_expenses} /></span>
      </Row>
      <div className="border-t">
        <Row label="Sof foyda" strong>
          <Amount value={data.net_profit} />
        </Row>
      </div>
      {full && 'artist_share' in data && (
        <>
          <Row label={`Administrator komissiyasi, ${formatPercent(data.admin_percentage ?? '0')}`}>
            <span className="money">− <Amount value={data.admin_commission ?? '0'} /></span>
          </Row>
          <div className="border-t">
            <Row label="Taqsimlanadi" strong>
              <Amount value={data.distributable_profit ?? '0'} />
            </Row>
          </div>
          <Row label={`${service.artist_name}, ${formatPercent(data.artist_percentage ?? '0')}`}>
            <Amount value={String(data.artist_share)} />
          </Row>
          {service.producer_name && (
            <Row label={`${service.producer_name}, ${formatPercent(data.producer_percentage ?? '0')}`}>
              <Amount value={String(data.producer_share)} />
            </Row>
          )}
        </>
      )}
    </dl>
  )
}

function ShareItem({ share, payable }: { share: Share; payable: boolean }) {
  const [paying, setPaying] = useState(false)
  return (
    <ListItem
      title={share.recipient_name}
      meta={`${RECIPIENT[share.recipient_type]}, ulush ${formatMoney(share.amount)}`}
      side={
        <>
          <Badge {...PAY_STATUS[share.status]} />
          <span className="text-sm text-muted">
            Qoldiq <Amount value={share.remaining} unit={false} className="font-medium text-ink" />
          </span>
        </>
      }
    >
      <div className="space-y-3">
        <ShareProgress share={share} />
        {payable && !isZero(share.available) && (
          <Button variant="secondary" className="w-full sm:w-auto" onClick={() => setPaying(true)}>
            <HandCoins className="size-4" /> To'lash
          </Button>
        )}
      </div>
      {paying && <PayoutDialog share={share} onClose={() => setPaying(false)} />}
    </ListItem>
  )
}

function AdjustDialog({ serviceId, onClose }: { serviceId: number; onClose: () => void }) {
  const form = useForm(
    { target: 'gross_delta', sign: '+', amount: '', reason: '' } as Record<'target' | 'sign' | 'amount' | 'reason', string>,
    (values) => ({
      amount: values.amount ? undefined : 'Farqni kiriting',
      reason: values.reason.trim().length > 2 ? undefined : 'Sababni yozing',
    }),
  )
  const { values, set, bind } = form
  const save = useAction(
    (data: typeof values, key) =>
      api.post(
        `/services/${serviceId}/settlement/adjust/`,
        { [data.target]: `${data.sign === '-' ? '-' : ''}${data.amount}`, reason: data.reason.trim() },
        key,
      ),
    { success: 'Tuzatish kiritildi', onSuccess: onClose, onError: form.applyServerError },
  )
  return (
    <Dialog title="Tuzatish kiritish" onClose={onClose}>
      <form onSubmit={form.submit((data) => save.mutate(data))} className="space-y-4" noValidate>
        <p className="text-muted">
          Faqat farqni kiriting. Komissiya va ulushlarni server o'sha kelishuv foizi bilan qayta hisoblaydi, asl hisob
          tarixda qoladi.
        </p>
        <Segments
          label="Nima o'zgardi"
          value={values.target}
          onChange={(value) => set('target', value)}
          options={[
            { value: 'gross_delta', label: 'Tushum' },
            { value: 'expense_delta', label: 'Xarajat' },
          ]}
        />
        <Segments
          label="Yo'nalish"
          value={values.sign}
          onChange={(value) => set('sign', value)}
          options={[
            { value: '+', label: "Ko'paydi" },
            { value: '-', label: 'Kamaydi' },
          ]}
        />
        <MoneyField label="Farq, UZS" required {...bind('amount')} />
        <TextArea label="Sabab" required rows={2} maxLength={300} {...bind('reason')} />
        <Button type="submit" busy={save.isPending} className="w-full">
          Tuzatishni saqlash
        </Button>
      </form>
    </Dialog>
  )
}

const signed = (value: string): string => (value.startsWith('-') || isZero(value) ? '' : '+') + formatMoney(value)

const AdjustmentItem = ({ item }: { item: Adjustment }) => (
  <ListItem
    title={item.reason}
    meta={
      <>
        {formatDateTime(item.created_at)} · {item.created_by}
        <br />
        {!isZero(item.gross_delta) && `Tushum ${signed(item.gross_delta)}. `}
        {!isZero(item.expense_delta) && `Xarajat ${signed(item.expense_delta)}. `}
        Komissiya {signed(item.commission_delta)}, san'atkor {signed(item.artist_delta)}, produser{' '}
        {signed(item.producer_delta)}
      </>
    }
  />
)

function SettlementCard({ service, state }: { service: ServiceDetail; state: SettlementState }) {
  const can = useCan()
  const me = useMe()
  const [dialog, setDialog] = useState<'adjust' | 'reverse' | null>(null)
  const { settlement, preview, history } = state
  const reverse = useAction(
    (reason: string) => api.post(`/services/${service.id}/settlement/reverse/`, { reason }),
    { success: 'Hisob-kitob bekor qilindi', onSuccess: () => setDialog(null) },
  )
  if (!settlement && !preview) {
    if (me.role === 'ADMIN') return null
    return (
      <Card title="Hisob-kitob">
        <p className="px-4 pb-4 text-muted">Xizmat yakunlanib, hisob tasdiqlangach ulushingiz shu yerda ko'rinadi.</p>
      </Card>
    )
  }
  return (
    <>
      <Card
        title={settlement ? 'Hisob-kitob' : 'Dastlabki hisob'}
        action={settlement && <span className="text-sm text-muted">{formatDate(settlement.approved_at)}</span>}
      >
        <Statement data={settlement ?? (preview as SettlementPreview)} service={service} />
        <div className="space-y-2 px-4 pb-4 empty:hidden">
          {preview && !preview.is_distributable && !isZero(preview.gross_income) && <LossNotice />}
          {preview && preview.pending_expenses > 0 && (
            <Notice>{preview.pending_expenses} ta xarajat tasdiqlanmagan va hisobga kirmagan.</Notice>
          )}
          {preview && !isZero(preview.unpaid_by_client) && (
            <Notice>Buyurtmachi hali {formatMoney(preview.unpaid_by_client)} to'lamagan. Hisob faqat tushgan pul bo'yicha.</Notice>
          )}
          {settlement && settlement.adjustments && settlement.adjustments.length > 0 && (
            <Notice tone="accent">
              Bu asl hisob. Tuzatishlardan keyingi ulushlar «Ulushlar» bo'limida, komissiya hozir{' '}
              {formatMoney(settlement.current_commission ?? '0')}.
            </Notice>
          )}
          {settlement && can('SETTLEMENTS_APPROVE') && (
            <div className="flex flex-wrap gap-2 pt-1">
              <Button variant="secondary" onClick={() => setDialog('adjust')}>
                Tuzatish kiritish
              </Button>
              <Button variant="danger" onClick={() => setDialog('reverse')}>
                Hisob-kitobni bekor qilish
              </Button>
            </div>
          )}
        </div>
      </Card>
      {settlement && settlement.shares.length > 0 && (
        <Card title={me.role === 'ADMIN' ? 'Ulushlar' : 'Mening ulushim'}>
          <List>
            {settlement.shares.map((share) => (
              <ShareItem key={share.id} share={share} payable={can('PAYOUTS_RECORD')} />
            ))}
          </List>
        </Card>
      )}
      {settlement?.adjustments && settlement.adjustments.length > 0 && (
        <Card title="Tuzatishlar">
          <List>
            {settlement.adjustments.map((item) => (
              <AdjustmentItem key={item.id} item={item} />
            ))}
          </List>
        </Card>
      )}
      {history.length > 0 && (
        <Card title="Bekor qilingan hisob-kitoblar">
          <List>
            {history.map((item) => (
              <ListItem
                key={item.id}
                title={`${item.revision}-hisob, ${formatDate(item.approved_at)}`}
                meta={`Sabab: ${item.reversal_reason}`}
                side={<Amount value={item.net_profit} unit={false} />}
              />
            ))}
          </List>
        </Card>
      )}
      {dialog === 'adjust' && <AdjustDialog serviceId={service.id} onClose={() => setDialog(null)} />}
      {dialog === 'reverse' && (
        <ConfirmDialog
          title="Hisob-kitobni bekor qilish"
          text="Ulushlar va komissiya bekor bo'ladi, xizmat «Yakunlangan» holatiga qaytadi. Ulush bo'yicha to'lov qilingan bo'lsa, avval uni bekor qiling."
          confirm="Bekor qilish"
          danger
          reason
          busy={reverse.isPending}
          onConfirm={(reason) => reverse.mutate(reason)}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}

const Section = ({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) => (
  <section className="min-w-0 space-y-2">
    <div className="flex min-h-10 flex-wrap items-center justify-between gap-2">
      <h2 className="font-semibold">{title}</h2>
      <div className="flex gap-1">{action}</div>
    </div>
    {children}
  </section>
)

function Payments({ service }: { service: ServiceDetail }) {
  const can = useCan()
  const [dialog, setDialog] = useState<'income' | 'refund' | null>(null)
  const open = OPEN.includes(service.status)
  const query = useList<Payment>('/payments/', { service: service.id })
  const allowed = open && can('INCOME_RECORD')
  return (
    <Section
      title="To'lovlar"
      action={
        allowed && (
          <>
            {!isZero(service.received_amount) && (
              <Button variant="quiet" onClick={() => setDialog('refund')}>
                Qaytarish
              </Button>
            )}
            <Button variant="quiet" onClick={() => setDialog('income')}>
              <Plus className="size-4" /> Tushum
            </Button>
          </>
        )
      }
    >
      <ListView
        query={query}
        empty={
          <Empty icon={HandCoins} title="Hali tushum yo'q" text={allowed ? "Oldindan to'lov yoki to'liq summani kiriting." : undefined} />
        }
      >
        {(payment) => <PaymentItem key={payment.id} payment={payment} locked={payment.kind !== 'PAYOUT' && !open} />}
      </ListView>
      {dialog && <ClientPaymentDialog serviceId={service.id} kind={dialog} onClose={() => setDialog(null)} />}
    </Section>
  )
}

function Expenses({ service }: { service: ServiceDetail }) {
  const can = useCan()
  const [adding, setAdding] = useState(false)
  const [opened, setOpened] = useState<Expense | null>(null)
  const query = useList<Expense>('/expenses/', { service: service.id })
  const allowed = OPEN.includes(service.status) && can('EXPENSES_SUBMIT')
  return (
    <Section
      title="Xarajatlar"
      action={
        allowed && (
          <Button variant="quiet" onClick={() => setAdding(true)}>
            <Plus className="size-4" /> Xarajat
          </Button>
        )
      }
    >
      <ListView query={query} empty={<Empty icon={ReceiptText} title="Xarajat kiritilmagan" />}>
        {(expense) => <ExpenseItem key={expense.id} expense={expense} onOpen={() => setOpened(expense)} />}
      </ListView>
      {adding && <NewExpenseDialog service={service} onClose={() => setAdding(false)} />}
      {opened && <ExpenseDialog expense={opened} onClose={() => setOpened(null)} />}
    </Section>
  )
}

function Attachments({ service }: { service: ServiceDetail }) {
  const can = useCan()
  const input = useRef<HTMLInputElement>(null)
  const download = useDownload()
  const upload = useAction(
    (file: File) => {
      const body = new FormData()
      body.set('file', file)
      return api.post(`/services/${service.id}/attachments/`, body)
    },
    { success: 'Fayl biriktirildi' },
  )
  const allowed = can('SERVICES_MANAGE')
  if (!allowed && !service.attachments.length) return null
  return (
    <Card
      title="Hujjat va rasmlar"
      action={
        allowed && (
          <>
            <input
              ref={input}
              type="file"
              hidden
              accept="image/jpeg,image/png,image/webp,application/pdf"
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) upload.mutate(file)
                event.target.value = ''
              }}
            />
            <Button variant="quiet" busy={upload.isPending} onClick={() => input.current?.click()}>
              <Paperclip className="size-4" /> Biriktirish
            </Button>
          </>
        )
      }
    >
      {service.attachments.length ? (
        <List>
          {service.attachments.map((file) => (
            <li key={file.id}>
              <button
                type="button"
                disabled={download.isPending}
                onClick={() =>
                  download.mutate({ kind: 'attachment', params: { service: service.id, file: file.id }, name: file.name })
                }
                className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-sunken"
              >
                <FileText className="size-5 shrink-0 text-muted" strokeWidth={1.6} />
                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                <Download className="size-4 text-muted" />
              </button>
            </li>
          ))}
        </List>
      ) : (
        <p className="px-4 pb-4 text-muted">Shartnoma yoki rasm biriktirilmagan.</p>
      )}
    </Card>
  )
}

function Details({ service }: { service: ServiceDetail }) {
  return (
    <Card title="Ma'lumotlar">
      <dl className="divide-y divide-line px-4 pb-2">
        <Row label="Kelishilgan summa" strong>
          <Amount value={service.agreed_amount} />
        </Row>
        <Row label="Tushgan">
          <Amount value={service.received_amount} />
        </Row>
        <Row label="Buyurtmachi to'lovi">
          <Badge {...PAY_STATUS[service.payment_status]} />
        </Row>
        <Row label="San'atkor">{service.artist_name}</Row>
        <Row label="Produser">{service.producer_name ?? "Yo'q"}</Row>
        <Row label="Kelishuv">
          {service.admin_percentage !== undefined && `komissiya ${formatPercent(service.admin_percentage)}, `}
          san'atkor {formatPercent(service.artist_percentage)}
          {service.producer_percentage !== undefined && `, produser ${formatPercent(service.producer_percentage)}`}
        </Row>
        <Row label="Buyurtmachi">{service.client_name}</Row>
        {service.client_phone && (
          <Row label="Telefon">
            <a href={`tel:${service.client_phone}`} className="text-accent">
              {service.client_phone}
            </a>
          </Row>
        )}
        {service.location && <Row label="Manzil">{service.location}</Row>}
        {service.notes && <Row label="Izoh">{service.notes}</Row>}
        {service.cancel_reason && <Row label="Bekor qilish sababi">{service.cancel_reason}</Row>}
      </dl>
    </Card>
  )
}

export function ServicePage() {
  const { id } = useParams()
  const can = useCan()
  const service = useGet<ServiceDetail>(`/services/${id}/`)
  const settlement = useGet<SettlementState>(`/services/${id}/settlement/`)
  const data = service.data
  const editable = data && ['DRAFT', ...OPEN].includes(data.status) && can('SERVICES_MANAGE')
  return (
    <Page
      title={data?.title ?? 'Xizmat'}
      subtitle={
        data && (
          <span className="flex flex-wrap items-center gap-2">
            {SERVICE_TYPE[data.service_type]}, {formatDate(data.event_date)} <Badge {...SERVICE_STATUS[data.status]} />
          </span>
        )
      }
      back="/services"
      action={
        editable && (
          <LinkButton to={`/services/${id}/edit`} variant="secondary">
            <Pencil className="size-4" /> Tahrirlash
          </LinkButton>
        )
      }
    >
      <Async query={service} rows={8}>
        {(item) => (
          <div className="space-y-4">
            <Actions service={item} preview={settlement.data?.preview ?? null} />
            <div className="grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
              <div className="min-w-0 space-y-4">
                <Async query={settlement}>{(state) => <SettlementCard service={item} state={state} />}</Async>
                {item.status !== 'DRAFT' && (
                  <>
                    <Payments service={item} />
                    <Expenses service={item} />
                  </>
                )}
              </div>
              <div className="min-w-0 space-y-4">
                <Details service={item} />
                <Attachments service={item} />
              </div>
            </div>
          </div>
        )}
      </Async>
    </Page>
  )
}
