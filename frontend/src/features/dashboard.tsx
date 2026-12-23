import { CalendarDays, ChevronRight, Plus, ReceiptText, Wallet } from 'lucide-react'
import { Link } from 'react-router'
import { BarList, IncomeExpenseChart, NetProfitChart } from '../components/charts'
import { ServiceItem, TransactionItem } from '../components/items'
import { Amount, Async, Card, Empty, LinkButton, List, Page, Stat, StatGrid } from '../components/ui'
import { isZero } from '../lib/format'
import { useGet } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Dashboard, Role } from '../lib/types'

const TITLE: Record<Role, string> = { ADMIN: 'Asosiy', PRODUCER: 'Mening ulushim', ARTIST: 'Mening balansim' }

const AllLink = ({ to }: { to: string }) => (
  <Link to={to} className="py-1 text-sm text-accent hover:underline">
    Hammasi
  </Link>
)

function Hero({ label, value, children }: { label: string; value: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl bg-accent p-5 text-accent-ink">
      <div className="opacity-85">{label}</div>
      <div className="money mt-1 text-3xl font-semibold">
        <Amount value={value} unit={false} className="text-inherit" /> <span className="text-lg font-normal opacity-85">UZS</span>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-current/25 pt-3 text-sm">{children}</dl>
    </section>
  )
}

const HeroFact = ({ label, value }: { label: string; value: string }) => (
  <div>
    <dt className="opacity-85">{label}</dt>
    <dd>
      <Amount value={value} unit={false} className="text-base font-medium text-inherit" />
    </dd>
  </div>
)

function Todo({ to, count, text }: { to: string; count: number; text: string }) {
  if (!count) return null
  return (
    <Link to={to} className="flex min-h-12 items-center gap-3 rounded-xl border bg-surface px-4 hover:bg-sunken">
      <span className="money rounded-md bg-warn-soft px-2 py-0.5 font-semibold text-warn">{count}</span>
      <span className="flex-1">{text}</span>
      <ChevronRight className="size-4 text-muted" />
    </Link>
  )
}

function AdminTop({ data }: { data: Dashboard }) {
  const { totals } = data
  return (
    <>
      <Hero label="Shu oy tushumi" value={data.month_income}>
        <HeroFact label="Bugungi tushum" value={data.today_income} />
        <HeroFact label="To'lanmagan ulushlar" value={totals.outstanding} />
      </Hero>
      <div className="grid gap-2 sm:grid-cols-2 empty:hidden">
        <Todo to="/expenses?status=PENDING" count={data.pending_expenses ?? 0} text="xarajat tasdiqlanishi kerak" />
        <Todo to="/services?status=SETTLE" count={data.awaiting_settlement ?? 0} text="xizmat hisob-kitob kutmoqda" />
      </div>
      <StatGrid>
        <Stat label="Umumiy tushum" value={totals.gross_income} />
        <Stat label="Xarajatlar" value={totals.approved_expenses} />
        <Stat label="Sof foyda" value={totals.net_profit} />
        <Stat label="Komissiya" value={totals.admin_commission ?? '0'} />
        <Stat label="San'atkorlar ulushi" value={totals.artist_total ?? '0'} />
        <Stat label="Produserlar ulushi" value={totals.producer_total ?? '0'} />
        <Stat label="To'langan ulushlar" value={totals.paid} />
        <Stat label="To'lanmagan" value={totals.outstanding} />
      </StatGrid>
    </>
  )
}

function PartnerTop({ data }: { data: Dashboard }) {
  const { totals } = data
  return (
    <>
      <Hero label="Olishim kerak bo'lgan pul" value={totals.outstanding}>
        <HeroFact label="Jami hisoblangan" value={totals.earned} />
        <HeroFact label="Olingan" value={totals.paid} />
      </Hero>
      {data.pending_expenses !== undefined && (
        <Todo to="/expenses?status=PENDING" count={data.pending_expenses} text="xarajat tasdiq kutmoqda" />
      )}
      <StatGrid>
        <Stat label="Shu oy tushumi" value={data.month_income} />
        <Stat label="Umumiy tushum" value={totals.gross_income} />
        <Stat label="Xarajatlar" value={totals.approved_expenses} />
        <Stat label="Sof foyda" value={totals.net_profit} />
      </StatGrid>
    </>
  )
}

function Analytics({ data }: { data: Dashboard }) {
  if (data.monthly.every((point) => isZero(point.income) && isZero(point.expenses))) return null
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="Oylik tushum va xarajat">
        <IncomeExpenseChart points={data.monthly} />
      </Card>
      <Card title="Sof foyda dinamikasi">
        <NetProfitChart points={data.monthly} />
      </Card>
      {data.top_artists && data.top_artists.length > 0 && (
        <Card title="San'atkorlar bo'yicha tushum" action={<AllLink to="/artists" />}>
          <BarList
            items={data.top_artists.map((artist) => ({
              key: artist.id,
              name: artist.name,
              value: artist.income,
              hint: `${artist.services} ta xizmat`,
            }))}
          />
        </Card>
      )}
      {data.by_type.length > 0 && (
        <Card title="Xizmat turlari bo'yicha tushum">
          <BarList
            items={data.by_type.map((type) => ({
              key: type.type,
              name: type.name,
              value: type.income,
              hint: `${type.services} ta`,
            }))}
          />
        </Card>
      )}
    </div>
  )
}

export function DashboardPage() {
  const me = useMe()
  const can = useCan()
  const query = useGet<Dashboard>('/dashboard/')
  const action =
    me.role === 'ADMIN' && can('SERVICES_MANAGE') ? (
      <LinkButton to="/services/new">
        <Plus className="size-4" /> Yangi xizmat
      </LinkButton>
    ) : (
      me.role === 'PRODUCER' &&
      can('EXPENSES_SUBMIT') && (
        <LinkButton to="/expenses?new=1">
          <Plus className="size-4" /> Xarajat
        </LinkButton>
      )
    )
  return (
    <Page title={TITLE[me.role]} subtitle={me.full_name} action={action}>
      <Async query={query} rows={8}>
        {(data) => (
          <div className="space-y-4">
            {me.role === 'ADMIN' ? <AdminTop data={data} /> : <PartnerTop data={data} />}
            <Analytics data={data} />
            <div className="grid items-start gap-4 lg:grid-cols-2">
              <Card title="So'nggi xizmatlar" action={<AllLink to="/services" />}>
                {data.recent_services.length ? (
                  <List>
                    {data.recent_services.map((service) => (
                      <ServiceItem key={service.id} service={service} hideArtist={me.role === 'ARTIST'} />
                    ))}
                  </List>
                ) : (
                  <Empty icon={CalendarDays} title="Hali xizmat yo'q" text="Tasdiqlangan xizmatlar shu yerda chiqadi." />
                )}
              </Card>
              <Card title="So'nggi pul harakatlari" action={<AllLink to="/transactions" />}>
                {data.recent_transactions.length ? (
                  <List>
                    {data.recent_transactions.map((entry) => (
                      <TransactionItem key={entry.id} entry={entry} />
                    ))}
                  </List>
                ) : (
                  <Empty
                    icon={me.role === 'ADMIN' ? ReceiptText : Wallet}
                    title="Hali pul harakati yo'q"
                    text="Tushum, xarajat va to'lovlar shu yerda chiqadi."
                  />
                )}
              </Card>
            </div>
          </div>
        )}
      </Async>
    </Page>
  )
}
