import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'
import { ToastProvider } from '../components/toast'
import { Skeleton } from '../components/ui'
import { SecondFactorPage, WelcomePage } from '../features/auth'
import { ApiError } from '../lib/api'
import { SessionProvider, useSession } from '../lib/session'
import type { Me } from '../lib/types'
import { Layout } from './layout'
import { NotFound, RouteError } from './not-found'

const client = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

/** Sahifalar alohida bo'laklarda yuklanadi. Rolga tegishli bo'lmagan manzil umuman ro'yxatga olinmaydi. */
function buildRouter(me: Me) {
  const isAdmin = me.role === 'ADMIN'
  const services = () => import('../features/services')
  const people = () => import('../features/people')
  const settings = () => import('../features/settings')
  return createBrowserRouter([
    {
      element: <Layout />,
      errorElement: <RouteError />,
      hydrateFallbackElement: <Skeleton />,
      children: [
        { index: true, lazy: async () => ({ Component: (await import('../features/dashboard')).DashboardPage }) },
        { path: 'login', element: <Navigate to="/" replace /> },
        { path: 'services', lazy: async () => ({ Component: (await services()).ServicesPage }) },
        {
          path: 'services/:id',
          lazy: async () => ({ Component: (await import('../features/service-detail')).ServicePage }),
        },
        { path: 'expenses', lazy: async () => ({ Component: (await import('../features/expenses')).ExpensesPage }) },
        { path: 'finance', lazy: async () => ({ Component: (await import('../features/finance')).FinancePage }) },
        {
          path: 'transactions',
          lazy: async () => ({ Component: (await import('../features/transactions')).TransactionsPage }),
        },
        { path: 'reports', lazy: async () => ({ Component: (await import('../features/reports')).ReportsPage }) },
        {
          path: 'notifications',
          lazy: async () => ({ Component: (await import('../features/notifications')).NotificationsPage }),
        },
        { path: 'profile', lazy: async () => ({ Component: (await import('../features/profile')).ProfilePage }) },
        ...(me.role === 'ARTIST'
          ? []
          : [
              { path: 'artists', lazy: async () => ({ Component: (await people()).ArtistsPage }) },
              { path: 'artists/:id', lazy: async () => ({ Component: (await people()).ArtistPage }) },
            ]),
        ...(isAdmin
          ? [
              { path: 'producers', lazy: async () => ({ Component: (await people()).ProducersPage }) },
              { path: 'producers/:id', lazy: async () => ({ Component: (await people()).ProducerPage }) },
              {
                path: 'services/new',
                lazy: async () => ({ Component: (await import('../features/service-form')).NewServicePage }),
              },
              {
                path: 'services/:id/edit',
                lazy: async () => ({ Component: (await import('../features/service-form')).EditServicePage }),
              },
              { path: 'settings', lazy: async () => ({ Component: (await settings()).SettingsPage }) },
              { path: 'settings/users', lazy: async () => ({ Component: (await settings()).UsersPage }) },
              { path: 'settings/audit', lazy: async () => ({ Component: (await settings()).AuditPage }) },
            ]
          : []),
        { path: '*', element: <NotFound /> },
      ],
    },
  ])
}

function Pages({ me }: { me: Me }) {
  const [router] = useState(() => buildRouter(me))
  return <RouterProvider router={router} />
}

function Root() {
  const { state } = useSession()
  if (state.status === 'loading') return <Skeleton rows={6} />
  if (state.status === 'guest') return <WelcomePage message={state.message} />
  if (state.status === 'second_factor') return <SecondFactorPage step={state.step} />
  return <Pages key={state.me.id} me={state.me} />
}

export const App = () => (
  <QueryClientProvider client={client}>
    <ToastProvider>
      <SessionProvider>
        <Root />
      </SessionProvider>
    </ToastProvider>
  </QueryClientProvider>
)
