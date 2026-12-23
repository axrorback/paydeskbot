import { ArrowLeftRight } from 'lucide-react'
import { useState } from 'react'
import { DateRange, SearchField, SelectField } from '../components/form'
import { TransactionItem } from '../components/items'
import { ListView } from '../components/list-view'
import { Empty, Page } from '../components/ui'
import { options, TRANSACTION_TYPE } from '../lib/labels'
import { useList } from '../lib/queries'
import { useMe } from '../lib/session'
import type { Transaction } from '../lib/types'

export function TransactionsPage() {
  const me = useMe()
  const [type, setType] = useState('')
  const [search, setSearch] = useState('')
  const [range, setRange] = useState({ from: '', to: '' })
  const query = useList<Transaction>('/transactions/', {
    type: type ? [type] : [],
    search,
    date_from: range.from,
    date_to: range.to,
  })
  const hidden = {
    ADMIN: [] as string[],
    PRODUCER: ['ADMIN_COMMISSION', 'ARTIST_PAYOUT'],
    ARTIST: ['ADMIN_COMMISSION', 'PRODUCER_PAYOUT'],
  }[me.role]
  return (
    <Page
      title={me.role === 'ADMIN' ? 'Tranzaksiyalar' : 'Pul harakati'}
      subtitle="Yozuvlar o'chirilmaydi. Xato teskari yozuv bilan tuzatiladi."
    >
      <div className="flex flex-wrap items-end gap-2">
        <SearchField placeholder="Xizmat, san'atkor yoki izoh" onSearch={setSearch} />
        <DateRange {...range} onChange={setRange} />
        <div className="basis-full sm:basis-52">
          <SelectField
            label="Turi"
            required
            value={type}
            onChange={setType}
            placeholder="Hammasi"
            options={options(TRANSACTION_TYPE).filter(({ value }) => !hidden.includes(value))}
          />
        </div>
      </div>
      <ListView query={query} empty={<Empty icon={ArrowLeftRight} title="Yozuv topilmadi" />}>
        {(entry) => <TransactionItem key={entry.id} entry={entry} />}
      </ListView>
    </Page>
  )
}
