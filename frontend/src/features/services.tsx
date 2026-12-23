import { CalendarDays, Plus } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { DateRange, SearchField, Segments } from '../components/form'
import { ServiceItem } from '../components/items'
import { ListView } from '../components/list-view'
import { Empty, LinkButton, Page } from '../components/ui'
import { useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Service } from '../lib/types'

const FILTERS: Record<string, { label: string; statuses: string[]; admin?: boolean }> = {
  '': { label: 'Hammasi', statuses: [] },
  DRAFT: { label: 'Qoralama', statuses: ['DRAFT'], admin: true },
  OPEN: { label: 'Ochiq', statuses: ['CONFIRMED', 'IN_PROGRESS'] },
  SETTLE: { label: 'Hisob-kitob kutmoqda', statuses: ['COMPLETED', 'SETTLEMENT_PENDING'] },
  SETTLED: { label: 'Yopilgan', statuses: ['SETTLED'] },
  CANCELLED: { label: 'Bekor qilingan', statuses: ['CANCELLED'] },
}

export function ServicesPage() {
  const me = useMe()
  const can = useCan()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const [search, setSearch] = useState('')
  const [range, setRange] = useState({ from: '', to: '' })
  const isAdmin = me.role === 'ADMIN'
  const query = useList<Service>('/services/', {
    status: FILTERS[status]?.statuses ?? [],
    search,
    date_from: range.from,
    date_to: range.to,
  })
  const filtered = Boolean(status || search || range.from || range.to)
  const canCreate = isAdmin && can('SERVICES_MANAGE')

  return (
    <Page
      title={me.role === 'ARTIST' ? 'Mening xizmatlarim' : 'Xizmatlar'}
      action={
        canCreate && (
          <LinkButton to="/services/new">
            <Plus className="size-4" /> Yangi xizmat
          </LinkButton>
        )
      }
    >
      <div className="flex flex-wrap gap-2">
        <SearchField placeholder="Nomi, buyurtmachi, manzil" onSearch={setSearch} />
        <DateRange {...range} onChange={setRange} />
      </div>
      <Segments
        label="Holat"
        value={status}
        onChange={(value) => setParams(value ? { status: value } : {}, { replace: true })}
        options={Object.entries(FILTERS)
          .filter(([, filter]) => isAdmin || !filter.admin)
          .map(([value, { label }]) => ({ value, label }))}
      />
      <ListView
        query={query}
        empty={
          filtered ? (
            <Empty icon={CalendarDays} title="Hech narsa topilmadi" text="Filtrni o'zgartirib ko'ring." />
          ) : (
            <Empty
              icon={CalendarDays}
              title="Hali xizmat yo'q"
              text={canCreate ? "Birinchi to'y yoki konsertni qo'shing." : "Sizga biriktirilgan xizmatlar shu yerda chiqadi."}
              action={canCreate && <LinkButton to="/services/new">Yangi xizmat</LinkButton>}
            />
          )
        }
      >
        {(service) => <ServiceItem key={service.id} service={service} hideArtist={me.role === 'ARTIST'} />}
      </ListView>
    </Page>
  )
}
