import { Plus, ReceiptText } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { DateRange, SearchField, Segments, SelectField } from '../components/form'
import { ExpenseItem } from '../components/items'
import { ListView } from '../components/list-view'
import { Button, Empty, Page } from '../components/ui'
import { EXPENSE_CATEGORY, options, statusOptions, EXPENSE_STATUS } from '../lib/labels'
import { useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Expense } from '../lib/types'
import { ExpenseDialog, NewExpenseDialog } from './expense-dialogs'

export function ExpensesPage() {
  const me = useMe()
  const can = useCan()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const [adding, setAdding] = useState(params.has('new') && can('EXPENSES_SUBMIT'))
  const [opened, setOpened] = useState<Expense | null>(null)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [range, setRange] = useState({ from: '', to: '' })
  const query = useList<Expense>('/expenses/', {
    status: status ? [status] : [],
    category,
    search,
    date_from: range.from,
    date_to: range.to,
  })
  return (
    <Page
      title="Xarajatlar"
      action={
        can('EXPENSES_SUBMIT') && (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" /> Xarajat
          </Button>
        )
      }
    >
      <div className="flex flex-wrap items-end gap-2">
        <SearchField placeholder="Xarajat yoki xizmat nomi" onSearch={setSearch} />
        <DateRange {...range} onChange={setRange} />
        <div className="basis-full sm:basis-44">
          <SelectField
            label="Kategoriya"
            required
            value={category}
            onChange={setCategory}
            placeholder="Hammasi"
            options={options(EXPENSE_CATEGORY)}
          />
        </div>
      </div>
      {me.role !== 'ARTIST' && (
        <Segments
          label="Holat"
          value={status}
          onChange={(value) => setParams(value ? { status: value } : {}, { replace: true })}
          options={[{ value: '', label: 'Hammasi' }, ...statusOptions(EXPENSE_STATUS)]}
        />
      )}
      <ListView
        query={query}
        empty={
          <Empty
            icon={ReceiptText}
            title="Xarajat topilmadi"
            text={me.role === 'ARTIST' ? "Tasdiqlangan xarajatlar shu yerda ko'rinadi." : "Filtrni o'zgartiring yoki yangi xarajat kiriting."}
          />
        }
      >
        {(expense) => <ExpenseItem key={expense.id} expense={expense} onOpen={() => setOpened(expense)} />}
      </ListView>
      {adding && <NewExpenseDialog onClose={() => setAdding(false)} />}
      {opened && <ExpenseDialog expense={opened} onClose={() => setOpened(null)} />}
    </Page>
  )
}
