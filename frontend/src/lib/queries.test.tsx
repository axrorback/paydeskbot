import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { expect, it, vi } from 'vitest'
import { ToastProvider } from '../components/toast'
import { api, ApiError, setUnauthorizedHandler, tokenStore, toQuery } from './api'
import { useAction, useGet } from './queries'

const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={client}>
      <ToastProvider>{children}</ToastProvider>
    </QueryClientProvider>
  )
}

it("aloqa uzilib qayta bosilsa o'sha idempotency kaliti, muvaffaqiyatdan keyin yangisi ketadi", async () => {
  const keys: (string | null)[] = []
  const fetchMock = vi.fn(async (_url: string, init: RequestInit) => {
    keys.push(new Headers(init.headers).get('Idempotency-Key'))
    if (keys.length === 1) throw new TypeError('uzildi')
    return reply(201, {})
  })
  vi.stubGlobal('fetch', fetchMock)
  const { result } = renderHook(() => useAction((body: object, key) => api.post('/payments/', body, key)), { wrapper })
  for (let i = 0; i < 3; i++) await act(() => result.current.mutateAsync({}).catch(() => undefined))
  expect(keys[0]).toBeTruthy()
  expect(keys[1]).toBe(keys[0])
  expect(keys[2]).not.toBe(keys[0])
})

it("amal paytida yo'lda bo'lgan eski javob ekranda qolmaydi", async () => {
  let release: () => void = () => undefined
  let saved = false
  vi.stubGlobal('fetch', async (_url: string, init: RequestInit) => {
    if (init.method === 'POST') {
      saved = true
      return reply(201, {})
    }
    if (!saved) {
      await new Promise<void>((resolve) => (release = resolve))
      return reply(200, 'eski')
    }
    return reply(200, 'yangi')
  })
  const { result } = renderHook(
    () => ({ list: useGet<string>('/x/'), save: useAction(() => api.post('/x/')) }),
    { wrapper },
  )
  await act(() => result.current.save.mutateAsync(undefined))
  release()
  await waitFor(() => expect(result.current.list.data).toBe('yangi'))
})

it('server xatosi maydonlarga ajraladi, 401 sessiyani yopadi', async () => {
  const closed = vi.fn()
  setUnauthorizedHandler(closed)
  tokenStore.set('t')
  vi.stubGlobal('fetch', async () => reply(400, { code: 'validation_error', message: 'M', fields: { amount: ['A', 'B'] } }))
  const error = await api.get('/x/').catch((e: unknown) => e)
  expect(error).toBeInstanceOf(ApiError)
  expect(error).toMatchObject({ status: 400, message: 'M', fields: { amount: 'A' } })
  expect(closed).not.toHaveBeenCalled()

  vi.stubGlobal('fetch', async () => new Response('<html>', { status: 401 }))
  await expect(api.get('/x/')).rejects.toMatchObject({ status: 401 })
  expect(closed).toHaveBeenCalledOnce()
})

it("bo'sh filtrlar so'rovga tushmaydi", () => {
  expect(toQuery({ a: '', b: null, c: undefined, d: false, e: ['x', 'y'], f: 0 })).toBe('?d=false&e=x&e=y&f=0')
})
