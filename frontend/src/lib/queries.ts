import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type UseQueryResult,
} from '@tanstack/react-query'
import { useRef } from 'react'
import { useToast } from '../components/toast'
import { api, ApiError, newKey, type Params } from './api'
import { openDownload } from './telegram'
import type { Page } from './types'

export function useGet<T>(path: string, params?: Params, enabled = true): UseQueryResult<T, Error> {
  return useQuery({ queryKey: [path, params ?? {}], queryFn: () => api.get<T>(path, params), enabled })
}

/** Sahifalangan ro'yxat. Filtr o'zgarganda eski natija yangisi kelguncha ko'rinib turadi. */
export function useList<T>(path: string, params: Params = {}, enabled = true) {
  const query = useInfiniteQuery({
    queryKey: [path, 'list', params],
    queryFn: ({ pageParam }) => api.get<Page<T>>(path, { ...params, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (last, _pages, page) => (last.next ? page + 1 : undefined),
    placeholderData: keepPreviousData,
    enabled,
  })
  return {
    ...query,
    items: query.data?.pages.flatMap((page) => page.results) ?? [],
    count: query.data?.pages[0]?.count ?? 0,
  }
}

interface ActionOptions<R> {
  success?: string
  onSuccess?: (result: R) => void
  /** Xato forma maydonlarida ko'rsatilsa, toast chiqarilmaydi. */
  onError?: (error: ApiError) => boolean
}

/**
 * O'zgartiruvchi amal. Bitta pul harakati ko'p ekranga ta'sir qiladi, shuning uchun muvaffaqiyatdan
 * keyin barcha so'rovlar yangilanadi. Idempotency kaliti faqat muvaffaqiyatdan keyin almashadi:
 * tarmoq uzilib, tugma qayta bosilsa, server ikkinchi yozuv yaratmaydi.
 */
export function useAction<V, R>(run: (variables: V, key: string) => Promise<R>, options: ActionOptions<R> = {}) {
  const client = useQueryClient()
  const toast = useToast()
  const key = useRef(newKey())
  /** Amaldan oldin boshlangan so'rov eski javob keltirishi mumkin, shuning uchun u avval to'xtatiladi. */
  const refresh = async () => {
    await client.cancelQueries()
    await client.invalidateQueries()
  }
  return useMutation<R, ApiError, V>({
    mutationFn: (variables) => run(variables, key.current),
    onSuccess: async (result) => {
      key.current = newKey()
      if (options.success) toast(options.success, 'good')
      options.onSuccess?.(result)
      await refresh()
    },
    onError: async (error) => {
      if (!options.onError?.(error)) toast(error.message, 'bad')
      // Boshqa odam holatni o'zgartirgan bo'lsa, ekrandagi eski raqamlar qolib ketmasin.
      if (error.status === 409) await refresh()
    },
  })
}

export function useDownload() {
  return useAction(
    async ({ kind, params, name }: { kind: 'report' | 'receipt' | 'attachment'; params: Params; name: string }) => {
      const { path } = await api.post<{ path: string }>('/downloads/', { kind, params })
      openDownload(path, name)
    },
  )
}
