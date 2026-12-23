const TOKEN_KEY = 'paydesk.token'
const TIMEOUT_MS = 30_000

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message)
  }
}

let onUnauthorized: () => void = () => undefined
export const setUnauthorizedHandler = (handler: () => void): void => {
  onUnauthorized = handler
}

export const tokenStore = {
  get: (): string | null => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string): void => sessionStorage.setItem(TOKEN_KEY, token),
  clear: (): void => sessionStorage.removeItem(TOKEN_KEY),
}

export type Params = Record<string, string | number | boolean | null | undefined | readonly string[]>

export function toQuery(params: Params = {}): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) value.forEach((item) => search.append(key, item))
    else if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

interface Options {
  body?: unknown
  idempotencyKey?: string
}

async function request(method: string, path: string, { body, idempotencyKey }: Options = {}): Promise<Response> {
  const headers = new Headers()
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (idempotencyKey) headers.set('Idempotency-Key', idempotencyKey)
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    })
  } catch {
    throw new ApiError(0, 'network', "Server bilan aloqa yo'q. Internetni tekshirib, qayta urinib ko'ring")
  }
  if (response.ok) return response
  const error = await toError(response)
  if (response.status === 401) onUnauthorized()
  throw error
}

async function toError(response: Response): Promise<ApiError> {
  const fallback =
    response.status === 429
      ? "Juda ko'p so'rov yuborildi. Birozdan keyin urinib ko'ring"
      : 'Serverda xatolik yuz berdi'
  try {
    const data = await response.json()
    const fields = Object.fromEntries(
      Object.entries((data.fields ?? {}) as Record<string, unknown>).map(([key, value]) => [
        key,
        String(Array.isArray(value) ? value[0] : value),
      ]),
    )
    const message = response.status === 429 ? fallback : (data.message ?? fallback)
    return new ApiError(response.status, data.code ?? 'error', message, fields)
  } catch {
    return new ApiError(response.status, 'error', fallback)
  }
}

async function json<T>(method: string, path: string, options?: Options): Promise<T> {
  const response = await request(method, path, options)
  return (response.status === 204 ? undefined : await response.json()) as T
}

export const api = {
  get: <T>(path: string, params?: Params) => json<T>('GET', path + toQuery(params)),
  post: <T>(path: string, body: unknown = {}, idempotencyKey?: string) =>
    json<T>('POST', path, { body, idempotencyKey }),
  patch: <T>(path: string, body: unknown) => json<T>('PATCH', path, { body }),
  put: <T>(path: string, body: unknown) => json<T>('PUT', path, { body }),
  delete: (path: string) => json<undefined>('DELETE', path),
  blob: async (path: string) => (await request('GET', path)).blob(),
}

export const newKey = (): string => crypto.randomUUID()
