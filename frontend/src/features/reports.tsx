import { ChartColumn, FileSpreadsheet, FileText } from 'lucide-react'
import { useState } from 'react'
import { BarList, IncomeExpenseChart, NetProfitChart } from '../components/charts'
import { DateRange, Segments } from '../components/form'
import { Picker } from '../components/picker'
import { Amount, Async, Button, Card, Empty, List, ListItem, Page, Row, Stat, StatGrid } from '../components/ui'
import { formatMoney, isZero, toIso, today } from '../lib/format'
import { RECIPIENT } from '../lib/labels'
import { useDownload, useGet } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Artist, NamedTotals, Report } from '../lib/types'

const monthsAgo = (count: number): string => {
  const [year = 0, month = 1] = today().split('-').map(Number)
  return toIso(new Date(Date.UTC(year, month - 1 - count, 1, 12)))
}

const PRESETS: Record<string, { label: string; granularity: string; from: () => string }> = {
  day: { label: 'Kunlik', granularity: 'day', from: () => monthsAgo(0) },
  week: { label: 'Haftalik', granularity: 'week', from: () => monthsAgo(2) },
  month: { label: 'Oylik', granularity: 'month', from: () => monthsAgo(11) },
  year: { label: 'Yillik', granularity: 'year', from: () => monthsAgo(48) },
}

const People = ({ title, rows }: { title: string; rows: NamedTotals[] }) =>
  rows.length > 0 && (
    <Card title={title}>
      <List>
        {rows.map((row) => (
          <ListItem
            key={row.id}
            title={row.name}
            meta={`${row.services} ta xizmat · xarajat ${formatMoney(row.expenses)}`}
            side={
              <>
                <Amount value={row.income} unit={false} className="font-medium" />
                <span className="text-sm text-muted">
                  foyda <Amount value={row.net} unit={false} />
                </span>
              </>
            }
          />
        ))}
      </List>
    </Card>
  )

function Body({ data }: { data: Report }) {
  const me = useMe()
  const { summary } = data
  const empty = data.series.every((point) => isZero(point.income) && isZero(point.expenses))
  return (
    <div className="space-y-4">
      <StatGrid>
        <Stat label="Tushum" value={summary.gross_income} />
        <Stat label="Xarajat" value={summary.approved_expenses} />
        <Stat label="Sof foyda" value={summary.net_profit} />
        {summary.admin_commission !== undefined ? (
          <Stat label="Komissiya" value={summary.admin_commission} />
        ) : (
          <Stat label="Mening ulushim" value={summary.earned} />
        )}
      </StatGrid>
      {empty ? (
        <Card>
          <Empty icon={ChartColumn} title="Bu davrda pul harakati yo'q" text="Boshqa sana oralig'ini tanlang." />
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Tushum va xarajat">
            <IncomeExpenseChart points={data.series} granularity={data.granularity} />
          </Card>
          <Card title="Sof foyda">
            <NetProfitChart points={data.series} granularity={data.granularity} />
          </Card>
        </div>
      )}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {me.role !== 'ARTIST' && <People title="San'atkorlar" rows={data.by_artist} />}
        {data.by_producer && <People title="Produserlar" rows={data.by_producer} />}
        {data.by_type.length > 0 && (
          <Card title="Xizmat turlari">
            <BarList items={data.by_type.map((r) => ({ key: r.type, name: r.name, value: r.income, hint: `${r.services} ta` }))} />
          </Card>
        )}
        {data.by_category.length > 0 && (
          <Card title="Xarajat kategoriyalari">
            <BarList items={data.by_category.map((r) => ({ key: r.category, name: r.name, value: r.amount, hint: `${r.count} ta` }))} />
          </Card>
        )}
        {data.services.total > 0 && (
          <Card title="Xizmatlar statistikasi">
            <dl className="divide-y divide-line px-4 pb-2">
              <Row label="Jami tadbirlar" strong>
                {data.services.total} ta
              </Row>
              <Row label="Kelishilgan summa">
                <Amount value={data.services.agreed_amount} />
              </Row>
              {data.services.by_status.map((row) => (
                <Row key={row.status} label={row.name}>
                  {row.count} ta
                </Row>
              ))}
            </dl>
          </Card>
        )}
        {data.unpaid.length > 0 && (
          <Card title="Hozirgi to'lanmagan mablag'lar">
            <List>
              {data.unpaid.map((row) => (
                <ListItem
                  key={row.share}
                  title={me.role === 'ADMIN' ? row.recipient : row.service}
                  meta={me.role === 'ADMIN' ? `${RECIPIENT[row.recipient_type]} · ${row.service}` : undefined}
                  side={<Amount value={row.remaining} unit={false} className="font-medium" />}
                />
              ))}
            </List>
          </Card>
        )}
      </div>
    </div>
  )
}

export function ReportsPage() {
  const me = useMe()
  const can = useCan()
  const [preset, setPreset] = useState('month')
  const [range, setRange] = useState({ from: monthsAgo(11), to: today() })
  const [artist, setArtist] = useState<Artist | null>(null)
  const params = {
    date_from: range.from,
    date_to: range.to,
    granularity: PRESETS[preset]?.granularity ?? 'month',
    ...(artist && { artist: artist.id }),
  }
  const query = useGet<Report>('/reports/', params, Boolean(range.from && range.to))
  const download = useDownload()
  const save = (format: 'pdf' | 'xlsx') =>
    download.mutate({
      kind: 'report',
      params: { ...params, file_format: format },
      name: `paydesk-${range.from}-${range.to}.${format}`,
    })
  return (
    <Page
      title="Hisobotlar"
      action={
        can('REPORTS_EXPORT') && (
          <div className="flex gap-2">
            <Button variant="secondary" disabled={download.isPending || !query.data} onClick={() => save('pdf')}>
              <FileText className="size-4" /> PDF
            </Button>
            <Button variant="secondary" disabled={download.isPending || !query.data} onClick={() => save('xlsx')}>
              <FileSpreadsheet className="size-4" /> Excel
            </Button>
          </div>
        )
      }
    >
      <Segments
        label="Davr birligi"
        value={preset}
        onChange={(value) => {
          setPreset(value)
          setRange({ from: PRESETS[value]?.from() ?? '', to: today() })
        }}
        options={Object.entries(PRESETS).map(([value, { label }]) => ({ value, label }))}
      />
      <div className="flex flex-wrap items-end gap-2">
        <DateRange {...range} onChange={setRange} />
        {me.role !== 'ARTIST' && (
          <div className="min-w-0 flex-1 basis-56">
            <Picker<Artist>
              label="San'atkor"
              required
              path="/artists/"
              text={(item) => ({ title: item.full_name })}
              selected={artist?.full_name ?? 'Barcha san\'atkorlar'}
              clearLabel="Barcha san'atkorlar"
              onSelect={setArtist}
            />
          </div>
        )}
      </div>
      <Async query={query} rows={8}>
        {(data) => <Body data={data} />}
      </Async>
    </Page>
  )
}
