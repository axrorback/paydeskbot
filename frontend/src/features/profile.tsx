import { useState } from 'react'
import { ConfirmDialog } from '../components/dialog'
import { TextField, Toggle, useForm } from '../components/form'
import { Badge, Button, Card, Page, Row } from '../components/ui'
import { api } from '../lib/api'
import { ROLE } from '../lib/labels'
import { useAction } from '../lib/queries'
import { useMe, useSession } from '../lib/session'

export function ProfilePage() {
  const me = useMe()
  const { logout, reload } = useSession()
  const [leaving, setLeaving] = useState(false)
  const form = useForm({ phone: me.phone }, (values) => ({
    phone: /^(\+?\d{9,15})?$/.test(values.phone) ? undefined : "+998901234567 ko'rinishida yozing",
  }))
  const save = useAction((body: Partial<Pick<typeof me, 'phone' | 'telegram_notifications'>>) => api.patch('/me/', body), {
    success: 'Saqlandi',
    onSuccess: () => void reload(),
    onError: form.applyServerError,
  })
  return (
    <Page title={me.full_name} subtitle={ROLE[me.role]}>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="Hisob">
          <dl className="divide-y divide-line px-4 pb-2">
            <Row label="Telegram">{me.telegram_username ? `@${me.telegram_username}` : (me.telegram_id ?? '–')}</Row>
            <Row label="Telegram ID">{me.telegram_id ?? '–'}</Row>
            {me.role === 'ADMIN' && (
              <Row label="Ikki bosqichli tasdiqlash">
                <Badge label={me.two_factor_enabled ? 'Yoqilgan' : "O'chirilgan"} tone={me.two_factor_enabled ? 'good' : 'warn'} />
              </Row>
            )}
          </dl>
          <form
            className="space-y-3 border-t p-4"
            noValidate
            onSubmit={form.submit(({ phone }) => save.mutate({ phone }))}
          >
            <TextField label="Telefon" type="tel" inputMode="tel" {...form.bind('phone')} />
            <Button type="submit" variant="secondary" busy={save.isPending} disabled={form.values.phone === me.phone}>
              Telefonni saqlash
            </Button>
          </form>
        </Card>
        <Card className="space-y-3 p-4">
          <Toggle
            label="Telegram xabarnomalari"
            hint="O'chirilsa xabarlar faqat ilovada ko'rinadi."
            checked={me.telegram_notifications}
            disabled={save.isPending}
            onChange={(telegram_notifications) => save.mutate({ telegram_notifications })}
          />
          <Button variant="danger" className="w-full" onClick={() => setLeaving(true)}>
            Chiqish
          </Button>
        </Card>
      </div>
      {leaving && (
        <ConfirmDialog
          title="Tizimdan chiqish"
          text="Bu qurilmadagi sessiya yopiladi."
          confirm="Chiqish"
          danger
          busy={false}
          onConfirm={() => void logout()}
          onClose={() => setLeaving(false)}
        />
      )}
    </Page>
  )
}
