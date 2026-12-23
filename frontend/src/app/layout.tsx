import {
  ArrowLeftRight,
  Bell,
  CalendarDays,
  ChartColumn,
  Clapperboard,
  House,
  Menu,
  MicVocal,
  ReceiptText,
  Settings,
  UserRound,
  Wallet,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, ScrollRestoration, useLocation, useNavigate, useNavigation } from 'react-router'
import { Dialog } from '../components/dialog'
import { cx } from '../components/ui'
import { ROLE } from '../lib/labels'
import { useGet } from '../lib/queries'
import { useMe } from '../lib/session'
import { whenReady } from '../lib/telegram'
import type { Me, Role } from '../lib/types'

interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  capability?: string
}

const NOTIFICATIONS: NavItem = { to: '/notifications', label: 'Bildirishnomalar', icon: Bell }
const PROFILE: NavItem = { to: '/profile', label: 'Profil', icon: UserRound }

/** Har bir rol o'z tilida: dastlabki to'rttasi mobil pastki panelda, qolgani "Yana" ichida. */
const NAV: Record<Role, NavItem[]> = {
  ADMIN: [
    { to: '/', label: 'Asosiy', icon: House },
    { to: '/services', label: 'Xizmatlar', icon: CalendarDays },
    { to: '/expenses', label: 'Xarajatlar', icon: ReceiptText },
    { to: '/finance', label: "To'lovlar", icon: Wallet },
    { to: '/artists', label: "San'atkorlar", icon: MicVocal },
    { to: '/producers', label: 'Produserlar', icon: Clapperboard },
    { to: '/transactions', label: 'Tranzaksiyalar', icon: ArrowLeftRight },
    { to: '/reports', label: 'Hisobotlar', icon: ChartColumn, capability: 'REPORTS_VIEW' },
    NOTIFICATIONS,
    { to: '/settings', label: 'Sozlamalar', icon: Settings },
    PROFILE,
  ],
  PRODUCER: [
    { to: '/', label: 'Asosiy', icon: House },
    { to: '/artists', label: "San'atkorlarim", icon: MicVocal },
    { to: '/services', label: 'Xizmatlar', icon: CalendarDays },
    { to: '/expenses', label: 'Xarajatlar', icon: ReceiptText },
    { to: '/finance', label: 'Mening ulushim', icon: Wallet },
    { to: '/transactions', label: 'Pul harakati', icon: ArrowLeftRight },
    { to: '/reports', label: 'Hisobotlar', icon: ChartColumn, capability: 'REPORTS_VIEW' },
    NOTIFICATIONS,
    PROFILE,
  ],
  ARTIST: [
    { to: '/', label: 'Balansim', icon: House },
    { to: '/services', label: 'Xizmatlarim', icon: CalendarDays },
    { to: '/finance', label: "To'lovlarim", icon: Wallet },
    { to: '/expenses', label: 'Xarajatlar', icon: ReceiptText },
    { to: '/transactions', label: 'Pul harakati', icon: ArrowLeftRight },
    { to: '/reports', label: 'Hisobotlar', icon: ChartColumn, capability: 'REPORTS_VIEW' },
    NOTIFICATIONS,
    PROFILE,
  ],
}

const navFor = (me: Me): NavItem[] =>
  NAV[me.role].filter((item) => !item.capability || me.capabilities.includes(item.capability))

const Count = ({ value }: { value: number }) =>
  value > 0 && (
    <span className="money rounded-full bg-bad px-1.5 text-xs leading-5 font-semibold text-surface">
      {value > 99 ? '99+' : value}
    </span>
  )

function useTelegramBackButton(): void {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  useEffect(() => {
    const back = () => navigate(-1)
    whenReady(({ BackButton }) => {
      if (pathname === '/') BackButton.hide()
      else BackButton.show()
      BackButton.onClick(back)
    })
    return () => whenReady(({ BackButton }) => BackButton.offClick(back))
  }, [pathname, navigate])
}

function MoreMenu({ items, unread }: { items: NavItem[]; unread: number }) {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const active = items.some((item) => pathname.startsWith(item.to))
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={cx('relative flex flex-col items-center gap-0.5 py-2 text-[11px]', active ? 'text-accent' : 'text-muted')}
      >
        <Menu className="size-5.5" strokeWidth={1.8} />
        Yana
        {unread > 0 && <span className="absolute top-1.5 left-1/2 ml-2 size-2 rounded-full bg-bad" />}
      </button>
      {open && (
        <Dialog title="Barcha bo'limlar" onClose={() => setOpen(false)}>
          <nav className="grid gap-1">
            {items.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cx('flex min-h-12 items-center gap-3 rounded-lg px-3', isActive ? 'bg-accent-soft text-accent' : 'hover:bg-sunken')
                }
              >
                <Icon className="size-5" strokeWidth={1.8} />
                <span className="flex-1">{label}</span>
                {to === '/notifications' && <Count value={unread} />}
              </NavLink>
            ))}
          </nav>
        </Dialog>
      )}
    </>
  )
}

export function Layout() {
  const me = useMe()
  const items = navFor(me)
  const navigation = useNavigation()
  const unread = useGet<{ unread: number }>('/notifications/unread/').data?.unread ?? 0
  useTelegramBackButton()

  return (
    <div className="lg:grid lg:grid-cols-[15rem_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col border-r bg-surface p-3 lg:flex">
        <div className="flex items-center gap-2.5 px-3 pt-2 pb-5">
          <img src="/icon.svg" alt="" className="size-8" />
          <span className="font-semibold">PayDesk</span>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto" aria-label="Asosiy">
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cx(
                  'flex min-h-10 items-center gap-3 rounded-lg px-3',
                  isActive ? 'bg-accent-soft font-medium text-accent' : 'text-muted hover:bg-sunken hover:text-ink',
                )
              }
            >
              <Icon className="size-5" strokeWidth={1.8} />
              <span className="flex-1">{label}</span>
              {to === '/notifications' && <Count value={unread} />}
            </NavLink>
          ))}
        </nav>
        <div className="border-t px-3 pt-3">
          <div className="truncate font-medium">{me.full_name}</div>
          <div className="text-sm text-muted">{ROLE[me.role]}</div>
        </div>
      </aside>

      <main className="min-w-0 pb-[calc(4.5rem+env(safe-area-inset-bottom))] lg:pb-0">
        {navigation.state !== 'idle' && (
          <div className="fixed inset-x-0 top-0 z-40 h-0.5 animate-pulse bg-accent" role="status" aria-label="Yuklanmoqda" />
        )}
        <Outlet />
      </main>

      <nav
        aria-label="Pastki panel"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        {items.slice(0, 4).map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cx('flex min-w-0 flex-col items-center gap-0.5 py-2 text-[11px]', isActive ? 'text-accent' : 'text-muted')
            }
          >
            <Icon className="size-5.5" strokeWidth={1.8} />
            <span className="max-w-full truncate">{label}</span>
          </NavLink>
        ))}
        <MoreMenu items={items.slice(4)} unread={unread} />
      </nav>
      <ScrollRestoration />
    </div>
  )
}
