import { HandCoins, Wallet } from 'lucide-react'
import { useState } from 'react'
import { SearchField, Segments } from '../components/form'
import { ListView } from '../components/list-view'
import { Amount, Async, Badge, Button, Empty, ListItem, Page, Stat, StatGrid } from '../components/ui'
import { formatMoney, isZero } from '../lib/format'
import { PAY_STATUS, RECIPIENT } from '../lib/labels'
import { useGet, useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Dashboard, Payment, Share } from '../lib/types'
import { PaymentItem, PayoutDialog, ShareProgress } from './money-dialogs'

const SHARE_FILTER: Record<string, string[]> = { unpaid: ['PENDING', 'PARTIAL'], paid: ['PAID'] }
const TITLE = { ADMIN: "To'lovlar", PRODUCER: 'Mening ulushim', ARTIST: "To'lovlarim" }

function Shares({ filter }: { filter: string }) {
  const me = useMe()
  const can = useCan()
  const [search, setSearch] = useState('')
  const [paying, setPaying] = useState<Share | null>(null)
  const query = useList<Share>('/shares/', { status: SHARE_FILTER[filter] ?? [], search })
  const isAdmin = me.role === 'ADMIN'
  return (
    <>
      {isAdmin && <SearchField placeholder="San'atkor yoki produser ismi" onSearch={setSearch} />}
      <ListView
        query={query}
        empty={
          <Empty
            icon={Wallet}
            title={filter === 'unpaid' ? "To'lanmagan ulush yo'q" : "To'langan ulush yo'q"}
            text="Ulushlar hisob-kitob tasdiqlangandan keyin paydo bo'ladi."
          />
        }
      >
        {(share) => (
          <ListItem
            key={share.id}
            to={`/services/${share.service}`}
            title={isAdmin ? share.recipient_name : share.service_title}
            meta={
              <>
                {isAdmin && `${RECIPIENT[share.recipient_type]} · ${share.service_title} · `}
                {formatMoney(share.paid_amount)} / {formatMoney(share.amount)}
              </>
            }
            side={
              <>
                <Amount value={share.remaining} unit={false} className="font-medium" />
                <Badge {...PAY_STATUS[share.status]} />
              </>
            }
          >
            <div className="space-y-3">
              <ShareProgress share={share} />
              {can('PAYOUTS_RECORD') && !isZero(share.available) && (
                <Button variant="secondary" className="w-full sm:w-auto" onClick={() => setPaying(share)}>
                  <HandCoins className="size-4" /> To'lash
                </Button>
              )}
            </div>
          </ListItem>
        )}
      </ListView>
      {paying && <PayoutDialog share={paying} onClose={() => setPaying(null)} />}
    </>
  )
}

function Payouts() {
  const query = useList<Payment>('/payments/', { kind: 'PAYOUT' })
  return (
    <ListView query={query} empty={<Empty icon={HandCoins} title="Hali to'lov qilinmagan" />}>
      {(payment) => <PaymentItem key={payment.id} payment={payment} showService />}
    </ListView>
  )
}

export function FinancePage() {
  const me = useMe()
  const [tab, setTab] = useState('unpaid')
  const query = useGet<Dashboard>('/dashboard/')
  return (
    <Page title={TITLE[me.role]}>
      <Async query={query} rows={2}>
        {({ totals }) => (
          <StatGrid>
            <Stat label="To'lanmagan qoldiq" value={totals.outstanding} />
            <Stat label="To'langan" value={totals.paid} />
            <Stat label="Jami ulush" value={totals.earned} />
            {totals.admin_commission !== undefined ? (
              <Stat label="Komissiya" value={totals.admin_commission} />
            ) : (
              <Stat label="Sof foyda" value={totals.net_profit} hint="Barcha xizmatlar" />
            )}
          </StatGrid>
        )}
      </Async>
      <Segments
        label="Bo'lim"
        value={tab}
        onChange={setTab}
        options={[
          { value: 'unpaid', label: "To'lanmagan" },
          { value: 'paid', label: "To'liq to'langan" },
          { value: 'payouts', label: "To'lovlar tarixi" },
        ]}
      />
      {tab === 'payouts' ? <Payouts /> : <Shares key={tab} filter={tab} />}
    </Page>
  )
}
