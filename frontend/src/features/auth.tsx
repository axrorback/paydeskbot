import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { TextField } from '../components/form'
import { Async, Button } from '../components/ui'
import { api } from '../lib/api'
import { useAction } from '../lib/queries'
import { useSession } from '../lib/session'
import { isTelegram } from '../lib/telegram'

const Shell = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-5 p-6">
    <img src="/icon.svg" alt="" className="size-12" />
    <h1 className="text-2xl font-semibold text-balance">{title}</h1>
    {children}
  </main>
)

export function WelcomePage({ message }: { message: string }) {
  const { reload } = useSession()
  const [busy, setBusy] = useState(false)
  const retry = async () => {
    setBusy(true)
    await reload()
    setBusy(false)
  }
  return (
    <Shell title="PayDesk ga kirish">
      {message && <p role="alert">{message}</p>}
      {isTelegram() ? (
        <Button busy={busy} onClick={() => void retry()}>
          Qaytadan kirish
        </Button>
      ) : (
        <>
          <p className="text-muted">
            Telegram botni oching va «Ilovani ochish» tugmasini bosing. Kompyuter brauzerida ishlash uchun botga{' '}
            <b className="text-ink">/login</b> deb yozing va kelgan havolani shu yerda oching.
          </p>
          {message && (
            <Button variant="secondary" busy={busy} onClick={() => void retry()}>
              Qayta urinish
            </Button>
          )}
        </>
      )}
    </Shell>
  )
}

function SetupSecret() {
  const setup = useQuery({
    queryKey: ['2fa-setup'],
    queryFn: () => api.post<{ secret: string; otpauth_url: string; qr: string }>('/auth/2fa/setup/'),
    // Qayta so'rov yangi kalit yaratadi va ko'chirilgan kalitni bekor qiladi, shuning uchun faqat bir marta.
    staleTime: 'static',
    gcTime: 0,
    retry: false,
  })
  return (
    <Async query={setup} rows={3}>
      {(data) => (
        <div className="space-y-3">
          <p className="text-muted">
            Moliyaviy ma'lumotlar himoyasi uchun administratordan ikkinchi kod so'raladi. Google Authenticator yoki
            shunga o'xshash ilovaga quyidagi kalitni qo'shing.
          </p>
          <img src={data.qr} alt="Autentifikator uchun QR kod" className="mx-auto w-44 rounded-lg bg-white p-2" />
          <a href={data.otpauth_url} className="block text-center text-accent underline">
            Shu telefondagi autentifikatorda ochish
          </a>
          <code className="block rounded-lg bg-sunken p-3 text-center text-sm break-all select-all">{data.secret}</code>
        </div>
      )}
    </Async>
  )
}

export function SecondFactorPage({ step }: { step: 'setup' | 'verify' }) {
  const { reload, logout } = useSession()
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const verify = useAction((value: string) => api.post('/auth/2fa/verify/', { code: value }), {
    onSuccess: () => void reload(),
    onError: (failure) => {
      setError(failure.message)
      return true
    },
  })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    verify.mutate(code)
  }
  return (
    <Shell title={step === 'setup' ? 'Ikki bosqichli tasdiqlashni yoqing' : 'Tasdiqlash kodini kiriting'}>
      {step === 'setup' ? <SetupSecret /> : <p className="text-muted">Autentifikator ilovasidagi 6 xonali kod.</p>}
      <form onSubmit={submit} className="space-y-3">
        <TextField
          label="Kod"
          required
          value={code}
          error={error}
          inputMode="numeric"
          autoComplete="one-time-code"
          onChange={(value) => {
            setError('')
            setCode(value.replace(/\D/g, '').slice(0, 6))
          }}
        />
        <Button type="submit" className="w-full" busy={verify.isPending} disabled={code.length !== 6}>
          Tasdiqlash
        </Button>
        <Button variant="quiet" className="w-full" onClick={() => void logout()}>
          Chiqish
        </Button>
      </form>
    </Shell>
  )
}
