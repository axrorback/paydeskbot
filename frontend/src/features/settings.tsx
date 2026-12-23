import { Plus, ScrollText, ShieldCheck, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { Dialog } from '../components/dialog'
import { DateRange, PercentField, REQUIRED, SearchField, TextField, Toggle, useForm } from '../components/form'
import { ListView } from '../components/list-view'
import { Async, Badge, Button, Card, Empty, List, ListItem, Page } from '../components/ui'
import { api } from '../lib/api'
import { complementPercent, formatDateTime, trimPercent } from '../lib/format'
import { AUDIT_ACTION, ROLE } from '../lib/labels'
import { useAction, useGet, useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { AuditEntry, Role, Terms, User } from '../lib/types'
import { InviteButton } from './people'

function TermsForm({ terms }: { terms: Terms }) {
  const can = useCan()
  const invalid = (value: string) => (complementPercent(value) === null ? '0 dan 100 gacha son kiriting' : undefined)
  const form = useForm(
    { admin_percentage: trimPercent(terms.admin_percentage), artist_percentage: trimPercent(terms.artist_percentage) },
    (values) => ({
      admin_percentage: invalid(values.admin_percentage),
      artist_percentage: invalid(values.artist_percentage),
    }),
  )
  const save = useAction((values: typeof form.values) => api.put('/settings/finance/', values), {
    success: 'Standart kelishuv yangilandi',
    onError: form.applyServerError,
  })
  return (
    <form className="space-y-4 px-4 pb-4" noValidate onSubmit={form.submit((values) => save.mutate(values))}>
      <p className="text-muted">
        Komissiya sof foydadan olinadi, qolgani san'atkor va produser o'rtasida bo'linadi. Mavjud xizmatlarga ta'sir
        qilmaydi.
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <PercentField label="Komissiya, %" required {...form.bind('admin_percentage')} />
        <PercentField label="San'atkor, %" required {...form.bind('artist_percentage')} />
        <div>
          <span className="mb-1 block text-sm font-medium">Produser, %</span>
          <output className="flex min-h-11 items-center rounded-lg bg-sunken px-3">
            {complementPercent(form.values.artist_percentage) ?? '–'}
          </output>
        </div>
      </div>
      {can('SETTINGS_MANAGE') && (
        <Button type="submit" busy={save.isPending}>
          Saqlash
        </Button>
      )}
    </form>
  )
}

export function SettingsPage() {
  const can = useCan()
  const query = useGet<Terms>('/settings/finance/')
  return (
    <Page title="Sozlamalar">
      <Card title="Standart kelishuv">
        <Async query={query} rows={2}>
          {(terms) => <TermsForm key={terms.admin_percentage + terms.artist_percentage} terms={terms} />}
        </Async>
      </Card>
      {(can('USERS_MANAGE') || can('AUDIT_VIEW')) && (
        <Card title="Boshqaruv">
          <List>
            {can('USERS_MANAGE') && (
              <ListItem
                to="/settings/users"
                leading={<UsersRound className="size-5 text-muted" strokeWidth={1.6} />}
                title="Foydalanuvchilar va ruxsatlar"
                meta="Administrator qo'shish, ruxsatlarni cheklash"
              />
            )}
            {can('AUDIT_VIEW') && (
              <ListItem
                to="/settings/audit"
                leading={<ScrollText className="size-5 text-muted" strokeWidth={1.6} />}
                title="Audit jurnali"
                meta="Kim, qachon, nimani o'zgartirgan"
              />
            )}
          </List>
        </Card>
      )}
    </Page>
  )
}

type CapabilityMap = Record<Role, { value: string; label: string }[]>

function UserDialog({ user, capabilities, onClose }: { user?: User; capabilities: CapabilityMap; onClose: () => void }) {
  const me = useMe()
  const role = user?.role ?? 'ADMIN'
  const available = capabilities[role]
  const isSelf = user?.id === me.id
  const form = useForm(
    {
      full_name: user?.full_name ?? '',
      phone: user?.phone ?? '',
      telegram_id: user?.telegram_id ? String(user.telegram_id) : '',
      is_active: user?.is_active ?? true,
      capabilities: user?.capabilities ?? available.map((item) => item.value),
    },
    (values) => ({
      full_name: values.full_name.trim() ? undefined : REQUIRED,
      phone: /^(\+?\d{9,15})?$/.test(values.phone) ? undefined : "+998901234567 ko'rinishida yozing",
    }),
  )
  const { values, bind, set } = form
  const save = useAction(
    (data: typeof values) => {
      const body = {
        full_name: data.full_name.trim(),
        phone: data.phone,
        telegram_id: data.telegram_id ? Number(data.telegram_id) : null,
        // Faol bo'lmagan foydalanuvchining ruxsatlari bo'sh keladi, ularni tasodifan o'chirib yubormaymiz.
        ...(!isSelf && { is_active: data.is_active, ...((!user || user.is_active) && { capabilities: data.capabilities }) }),
      }
      return user ? api.patch(`/users/${user.id}/`, body) : api.post('/users/', body)
    },
    { success: 'Saqlandi', onSuccess: onClose, onError: form.applyServerError },
  )
  return (
    <Dialog title={user?.full_name ?? 'Yangi administrator'} onClose={onClose}>
      <form className="space-y-4" noValidate onSubmit={form.submit((data) => save.mutate(data))}>
        <TextField label="Ism familiya" required maxLength={150} {...bind('full_name')} />
        <TextField label="Telefon" type="tel" inputMode="tel" {...bind('phone')} />
        <TextField
          label="Telegram ID"
          inputMode="numeric"
          hint="Almashtirilsa odam barcha qurilmalardan chiqariladi."
          value={values.telegram_id}
          error={form.errors.telegram_id}
          onChange={(value) => set('telegram_id', value.replace(/\D/g, '').slice(0, 15))}
        />
        {!isSelf && (
          <>
            {user && <Toggle label="Faol" checked={values.is_active} onChange={(value) => set('is_active', value)} />}
            {(!user || user.is_active) && (
              <fieldset>
                <legend className="mb-1 font-medium">Ruxsatlar</legend>
                {available.map(({ value, label }) => (
                  <Toggle
                    key={value}
                    label={label}
                    checked={values.capabilities.includes(value)}
                    onChange={(on) =>
                      set('capabilities', on ? [...values.capabilities, value] : values.capabilities.filter((c) => c !== value))
                    }
                  />
                ))}
              </fieldset>
            )}
          </>
        )}
        <Button type="submit" busy={save.isPending} className="w-full">
          Saqlash
        </Button>
      </form>
    </Dialog>
  )
}

export function UsersPage() {
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<User | 'new' | null>(null)
  const query = useList<User>('/users/', { search })
  const capabilities = useGet<CapabilityMap>('/capabilities/')
  return (
    <Page
      title="Foydalanuvchilar"
      back="/settings"
      action={
        <Button onClick={() => setEditing('new')} disabled={!capabilities.data}>
          <Plus className="size-4" /> Administrator
        </Button>
      }
    >
      <SearchField placeholder="Ism bo'yicha qidirish" onSearch={setSearch} />
      <ListView query={query} empty={<Empty icon={UsersRound} title="Topilmadi" />}>
        {(user) => (
          <ListItem
            key={user.id}
            title={user.full_name}
            meta={`${ROLE[user.role]} · ${user.telegram_id ? `Telegram ${user.telegram_username ? `@${user.telegram_username}` : user.telegram_id}` : "Telegram bog'lanmagan"}`}
            side={!user.is_active && <Badge label="Faol emas" tone="bad" />}
          >
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" disabled={!capabilities.data} onClick={() => setEditing(user)}>
                <ShieldCheck className="size-4" /> Ruxsatlar
              </Button>
              {!user.telegram_id && user.is_active && <InviteButton path={`/users/${user.id}/invite/`} />}
            </div>
          </ListItem>
        )}
      </ListView>
      {editing && capabilities.data && (
        <UserDialog
          user={editing === 'new' ? undefined : editing}
          capabilities={capabilities.data}
          onClose={() => setEditing(null)}
        />
      )}
    </Page>
  )
}

const show = (value: unknown): string =>
  value === null || value === '' ? "bo'sh" : Array.isArray(value) ? value.join(', ') || "bo'sh" : String(value)

function Changes({ entry }: { entry: AuditEntry }) {
  const names = [...new Set([...Object.keys(entry.old_values), ...Object.keys(entry.new_values)])]
  if (!names.length) return null
  return (
    <details className="text-sm">
      <summary className="inline-block py-1 text-accent">O'zgarishlar</summary>
      <dl className="mt-1 space-y-1 rounded-lg bg-sunken p-3">
        {names.map((name) => (
          <div key={name} className="break-words">
            <dt className="inline text-muted">{name}: </dt>
            <dd className="inline">
              {name in entry.old_values && <span className="text-muted line-through">{show(entry.old_values[name])}</span>}{' '}
              {name in entry.new_values && show(entry.new_values[name])}
            </dd>
          </div>
        ))}
      </dl>
    </details>
  )
}

const CHANNEL: Record<string, string> = { web: 'ilova', bot: 'bot', system: 'tizim' }

export function AuditPage() {
  const [range, setRange] = useState({ from: '', to: '' })
  const query = useList<AuditEntry>('/audit-logs/', { date_from: range.from, date_to: range.to })
  return (
    <Page title="Audit jurnali" subtitle="Yozuvlarni hech kim o'zgartira yoki o'chira olmaydi." back="/settings">
      <DateRange {...range} onChange={setRange} />
      <ListView query={query} empty={<Empty icon={ScrollText} title="Yozuv topilmadi" />}>
        {(entry) => (
          <ListItem
            key={entry.id}
            title={`${entry.user_name}: ${AUDIT_ACTION[entry.action] ?? entry.action}`}
            meta={`${formatDateTime(entry.created_at)} · ${entry.object_type} #${entry.object_id} · ${CHANNEL[entry.channel] ?? entry.channel}${entry.ip_address ? ` · ${entry.ip_address}` : ''}`}
          >
            <Changes entry={entry} />
          </ListItem>
        )}
      </ListView>
    </Page>
  )
}
