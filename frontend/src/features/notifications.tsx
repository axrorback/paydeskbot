import { Bell } from 'lucide-react'
import { ListView } from '../components/list-view'
import { Button, Empty, ListItem, Page } from '../components/ui'
import { api } from '../lib/api'
import { formatDateTime } from '../lib/format'
import { useAction, useList } from '../lib/queries'
import type { Notification } from '../lib/types'

export function NotificationsPage() {
  const query = useList<Notification>('/notifications/')
  const read = useAction((ids: number[] | undefined) => api.post('/notifications/read/', ids ? { ids } : {}))
  const hasUnread = query.items.some((item) => !item.read_at)
  return (
    <Page
      title="Bildirishnomalar"
      action={
        hasUnread && (
          <Button variant="secondary" busy={read.isPending} onClick={() => read.mutate(undefined)}>
            Hammasini o'qilgan qilish
          </Button>
        )
      }
    >
      <ListView
        query={query}
        empty={<Empty icon={Bell} title="Bildirishnoma yo'q" text="Xizmat, xarajat va to'lov xabarlari shu yerda saqlanadi." />}
      >
        {(item) => (
          <div key={item.id} onClickCapture={() => !item.read_at && read.mutate([item.id])}>
            <ListItem
              to={item.service ? `/services/${item.service}` : undefined}
              leading={
                <span
                  className={`size-2 shrink-0 self-start rounded-full mt-2 ${item.read_at ? 'bg-transparent' : 'bg-accent'}`}
                  aria-label={item.read_at ? undefined : "O'qilmagan"}
                />
              }
              title={<span className="font-normal whitespace-pre-line">{item.text}</span>}
              meta={formatDateTime(item.created_at)}
            />
          </div>
        )}
      </ListView>
    </Page>
  )
}
