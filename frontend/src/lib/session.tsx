import { useQueryClient } from '@tanstack/react-query'
import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, ApiError, setUnauthorizedHandler, tokenStore } from './api'
import { getInitData, loginToken } from './telegram'
import type { Me, SecondFactor } from './types'

type State =
  | { status: 'loading' }
  | { status: 'guest'; message: string }
  | { status: 'second_factor'; step: 'setup' | 'verify' }
  | { status: 'ready'; me: Me }

interface Session {
  state: State
  reload: () => Promise<void>
  logout: () => Promise<void>
}

const SessionContext = createContext<Session | null>(null)
let tokenUsed = false

async function openSession(): Promise<SecondFactor | null> {
  if (loginToken && !tokenUsed) {
    tokenUsed = true
    tokenStore.clear()
    const session = await api.post<{ token: string; second_factor: SecondFactor }>('/auth/web/', { token: loginToken })
    tokenStore.set(session.token)
    return session.second_factor
  }
  if (tokenStore.get()) {
    try {
      return (await api.get<{ second_factor: SecondFactor }>('/auth/session/')).second_factor
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error
      tokenStore.clear()
    }
  }
  const initData = getInitData()
  if (!initData) return null
  const session = await api.post<{ token: string; second_factor: SecondFactor }>('/auth/telegram/', {
    init_data: initData,
  })
  tokenStore.set(session.token)
  return session.second_factor
}

async function resolveState(): Promise<State> {
  try {
    const step = await openSession()
    if (step === null) return { status: 'guest', message: '' }
    if (step !== 'none') return { status: 'second_factor', step }
    return { status: 'ready', me: await api.get<Me>('/me/') }
  } catch (error) {
    return { status: 'guest', message: error instanceof Error ? error.message : 'Kirishda xatolik' }
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [state, setState] = useState<State>({ status: 'loading' })

  const reload = useCallback(async () => setState(await resolveState()), [])

  const logout = useCallback(async () => {
    await api.delete('/auth/session/').catch(() => undefined)
    tokenStore.clear()
    client.clear()
    setState({ status: 'guest', message: 'Tizimdan chiqdingiz.' })
  }, [client])

  useEffect(() => {
    let active = true
    void resolveState().then((next) => active && setState(next))
    setUnauthorizedHandler(() => {
      tokenStore.clear()
      setState({ status: 'guest', message: 'Sessiya tugadi. Qaytadan kiring.' })
    })
    return () => {
      active = false
    }
  }, [])

  const value = useMemo(() => ({ state, reload, logout }), [state, reload, logout])
  return <SessionContext value={value}>{children}</SessionContext>
}

export function useSession(): Session {
  const session = use(SessionContext)
  if (!session) throw new Error('SessionProvider topilmadi')
  return session
}

export function useMe(): Me {
  const { state } = useSession()
  if (state.status !== 'ready') throw new Error('Foydalanuvchi aniqlanmagan')
  return state.me
}

/** Tugmani ko'rsatish yoki yashirish uchun. Haqiqiy tekshiruv serverda. */
export function useCan(): (capability: string) => boolean {
  const me = useMe()
  return (capability) => me.capabilities.includes(capability)
}
