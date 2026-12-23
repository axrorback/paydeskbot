import type { ReactNode } from 'react'
import type { useList } from '../lib/queries'
import { Button, Card, cx, ErrorState, List, Skeleton } from './ui'

/** Sahifalangan ro'yxat uchun umumiy qobiq: yuklanish, xato, bo'sh holat va "yana ko'rsatish". */
export function ListView<T>({
  query,
  empty,
  children,
}: {
  query: ReturnType<typeof useList<T>>
  empty: ReactNode
  children: (item: T) => ReactNode
}) {
  if (query.isPending) return <Card><Skeleton /></Card>
  if (query.error && !query.items.length)
    return <Card><ErrorState error={query.error} retry={() => void query.refetch()} /></Card>
  if (!query.items.length) return <Card>{empty}</Card>
  return (
    <Card className={cx('overflow-hidden', query.isPlaceholderData && 'opacity-60')}>
      <List>{query.items.map(children)}</List>
      {query.hasNextPage && (
        <div className="border-t p-2">
          <Button
            variant="quiet"
            className="w-full"
            busy={query.isFetchingNextPage}
            onClick={() => void query.fetchNextPage()}
          >
            Yana ko'rsatish ({query.count - query.items.length})
          </Button>
        </div>
      )}
    </Card>
  )
}
