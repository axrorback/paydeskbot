import { EXPENSE_CATEGORY, EXPENSE_STATUS, PAY_STATUS, SERVICE_STATUS, SERVICE_TYPE, TRANSACTION_TYPE } from '../lib/labels'
import { formatDate } from '../lib/format'
import type { Expense, Service, Transaction } from '../lib/types'
import { Amount, Badge, ListItem } from './ui'

export const ServiceItem = ({ service, hideArtist }: { service: Service; hideArtist?: boolean }) => (
  <ListItem
    to={`/services/${service.id}`}
    title={service.title}
    meta={
      <>
        {formatDate(service.event_date)} · {SERVICE_TYPE[service.service_type]}
        {!hideArtist && ` · ${service.artist_name}`}
      </>
    }
    side={
      <>
        <Amount value={service.agreed_amount} unit={false} className="font-medium" />
        <Badge {...SERVICE_STATUS[service.status]} />
        {service.payment_status === 'PARTIAL' && <span className="text-xs text-muted">{PAY_STATUS.PARTIAL.label} tushgan</span>}
      </>
    }
  />
)

/** Ishora hisobdagi ta'sirni ko'rsatadi: tushum plyus, qolgan hammasi chiqim. */
export function TransactionItem({ entry }: { entry: Transaction }) {
  const outgoing = entry.bucket !== 'INCOME'
  const negative = entry.amount.startsWith('-')
  const sign = outgoing === negative ? '+' : '−'
  return (
    <ListItem
      to={`/services/${entry.service}`}
      title={`${TRANSACTION_TYPE[entry.type] ?? entry.type}${entry.recipient_name ? `: ${entry.recipient_name}` : ''}`}
      meta={
        <>
          {formatDate(entry.occurred_on)} · {entry.service_title}
          {entry.note && ` · ${entry.note}`}
        </>
      }
      side={
        <span className={sign === '+' ? 'money font-medium text-good' : 'money font-medium'}>
          {sign}
          <Amount value={entry.amount.replace('-', '')} unit={false} />
        </span>
      }
    />
  )
}

export const ExpenseItem = ({ expense, onOpen }: { expense: Expense; onOpen: () => void }) => (
  <li>
    <button type="button" onClick={onOpen} className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-sunken">
      <span className="min-w-0 flex-1">
        <span className="block font-medium break-words">{expense.title}</span>
        <span className="block text-sm break-words text-muted">
          {EXPENSE_CATEGORY[expense.category]} · {expense.service_title} · {formatDate(expense.spent_on)}
        </span>
      </span>
      <span className="flex shrink-0 flex-col items-end gap-1">
        <Amount value={expense.amount} unit={false} className="font-medium" />
        <Badge {...EXPENSE_STATUS[expense.status]} />
      </span>
    </button>
  </li>
)
