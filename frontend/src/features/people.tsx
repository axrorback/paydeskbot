import { Camera, Copy, MicVocal, Pencil, Plus, Send, UsersRound } from 'lucide-react'
import { useRef, useState } from 'react'
import { useParams } from 'react-router'
import { Dialog } from '../components/dialog'
import { PercentField, REQUIRED, SearchField, Segments, TextField, Toggle, useForm } from '../components/form'
import { ServiceItem } from '../components/items'
import { ListView } from '../components/list-view'
import { Picker } from '../components/picker'
import { Amount, Async, Badge, Button, Card, Empty, ListItem, Notice, Page, Row, Stat, StatGrid } from '../components/ui'
import { api } from '../lib/api'
import { formatMoney, formatPercent, isZero, trimPercent } from '../lib/format'
import { useAction, useGet, useList } from '../lib/queries'
import { useCan, useMe } from '../lib/session'
import type { Artist, Producer, Service } from '../lib/types'
import { SecureImage } from './expense-dialogs'

type Kind = 'artists' | 'producers'
type Person = Artist | Producer

interface Values extends Record<string, unknown> {
  full_name: string
  phone: string
  telegram_id: string
  is_active: boolean
  default_percentage: string
  producer: number | null
  producer_name: string
}

function PersonDialog({ kind, person, onClose }: { kind: Kind; person?: Person; onClose: () => void }) {
  const isArtist = kind === 'artists'
  const artist = isArtist ? (person as Artist | undefined) : undefined
  const form = useForm<Values>(
    {
      full_name: person?.full_name ?? '',
      phone: person?.phone ?? '',
      telegram_id: person?.telegram_id ? String(person.telegram_id) : '',
      is_active: person?.is_active ?? true,
      default_percentage: person?.default_percentage ? trimPercent(person.default_percentage) : '',
      producer: artist?.producer ?? null,
      producer_name: artist?.producer_name ?? '',
    },
    (values) => ({
      full_name: values.full_name.trim() ? undefined : REQUIRED,
      phone: /^(\+?\d{9,15})?$/.test(values.phone) ? undefined : "+998901234567 ko'rinishida yozing",
      default_percentage: Number(values.default_percentage || 0) <= 100 ? undefined : '0 dan 100 gacha',
    }),
  )
  const { values, bind, set } = form
  const save = useAction(
    (data: Values) => {
      const body = {
        full_name: data.full_name.trim(),
        phone: data.phone,
        telegram_id: data.telegram_id ? Number(data.telegram_id) : null,
        is_active: data.is_active,
        default_percentage: data.default_percentage || null,
        ...(isArtist && { producer: data.producer }),
      }
      return person ? api.patch(`/${kind}/${person.id}/`, body) : api.post(`/${kind}/`, body)
    },
    { success: 'Saqlandi', onSuccess: onClose, onError: form.applyServerError },
  )
  const noun = isArtist ? "san'atkor" : 'produser'
  return (
    <Dialog title={person ? person.full_name : `Yangi ${noun}`} onClose={onClose}>
      <form onSubmit={form.submit((data) => save.mutate(data))} className="space-y-4" noValidate>
        <TextField label="Ism familiya" required maxLength={150} {...bind('full_name')} />
        <TextField label="Telefon" type="tel" inputMode="tel" placeholder="+998901234567" {...bind('phone')} />
        {isArtist && (
          <Picker<Producer>
            label="Produser"
            path="/producers/"
            params={{ is_active: true }}
            text={(item) => ({ title: item.full_name })}
            selected={values.producer_name}
            clearLabel="Produsersiz"
            error={form.errors.producer}
            onSelect={(item) => {
              set('producer', item?.id ?? null)
              set('producer_name', item?.full_name ?? '')
            }}
          />
        )}
        <PercentField
          label={isArtist ? "San'atkorning standart ulushi, %" : 'Produserning standart ulushi, %'}
          hint="Bo'sh qolsa umumiy sozlamadagi foiz ishlaydi. Faqat yangi xizmatlarga ta'sir qiladi."
          {...bind('default_percentage')}
        />
        <TextField
          label="Telegram ID"
          inputMode="numeric"
          hint="Bilmasangiz bo'sh qoldiring va keyin taklif havolasini yuboring."
          value={values.telegram_id}
          error={form.errors.telegram_id}
          onChange={(value) => set('telegram_id', value.replace(/\D/g, '').slice(0, 15))}
        />
        {person && (
          <Toggle
            label="Faol"
            hint="O'chirilsa tizimga kira olmaydi, tarix saqlanadi."
            checked={values.is_active}
            onChange={(value) => set('is_active', value)}
          />
        )}
        <Button type="submit" busy={save.isPending} className="w-full">
          Saqlash
        </Button>
      </form>
    </Dialog>
  )
}

export function InviteButton({ path }: { path: string }) {
  const [url, setUrl] = useState('')
  const [copied, setCopied] = useState(false)
  const invite = useAction(() => api.post<{ url: string }>(path), { onSuccess: (result) => setUrl(result.url) })
  const copy = async () => {
    await navigator.clipboard.writeText(url)
    setCopied(true)
  }
  return (
    <>
      <Button variant="secondary" busy={invite.isPending} onClick={() => invite.mutate(undefined)}>
        <Send className="size-4" /> Taklif havolasi
      </Button>
      {url && (
        <Dialog title="Taklif havolasi" onClose={() => setUrl('')}>
          <div className="space-y-3">
            <p className="text-muted">
              Havolani shu odamning o'ziga yuboring. U botni ochsa hisobi bog'lanadi. 7 kun va faqat bir marta ishlaydi.
            </p>
            <code className="block rounded-lg bg-sunken p-3 text-sm break-all select-all">{url}</code>
            <Button className="w-full" onClick={() => void copy()}>
              <Copy className="size-4" /> {copied ? 'Nusxalandi' : 'Nusxalash'}
            </Button>
          </div>
        </Dialog>
      )}
    </>
  )
}

function Avatar({ name, photo, size = 'size-10' }: { name: string; photo?: string; size?: string }) {
  if (photo) return <div className={`${size} shrink-0 overflow-hidden rounded-full bg-sunken`}><SecureImage path={photo} alt="" className="size-full object-cover" /></div>
  const initials = name.split(' ').slice(0, 2).map((part) => part[0]).join('')
  return (
    <span aria-hidden className={`${size} grid shrink-0 place-items-center rounded-full bg-accent-soft font-medium text-accent`}>
      {initials}
    </span>
  )
}

const ACTIVE = [
  { value: 'true', label: 'Faol' },
  { value: 'false', label: 'Faol emas' },
]

function PeoplePage({ kind }: { kind: Kind }) {
  const me = useMe()
  const can = useCan()
  const [search, setSearch] = useState('')
  const [active, setActive] = useState('true')
  const [adding, setAdding] = useState(false)
  const isArtist = kind === 'artists'
  const isAdmin = me.role === 'ADMIN'
  const query = useList<Person>(`/${kind}/`, { search, is_active: active })
  const canManage = can('PEOPLE_MANAGE')
  return (
    <Page
      title={isArtist ? (isAdmin ? "San'atkorlar" : "Mening san'atkorlarim") : 'Produserlar'}
      action={
        canManage && (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" /> {isArtist ? "San'atkor" : 'Produser'}
          </Button>
        )
      }
    >
      <div className="flex flex-wrap items-center gap-3">
        <SearchField placeholder="Ism bo'yicha qidirish" onSearch={setSearch} />
        <Segments label="Faollik" value={active} onChange={setActive} options={ACTIVE} />
      </div>
      <ListView
        query={query}
        empty={
          <Empty
            icon={isArtist ? MicVocal : UsersRound}
            title={search ? 'Topilmadi' : "Ro'yxat bo'sh"}
            text={canManage && !search ? "Birinchisini qo'shing va unga taklif havolasini yuboring." : undefined}
          />
        }
      >
        {(person) => (
          <ListItem
            key={person.id}
            to={`/${kind}/${person.id}`}
            leading={
              <Avatar
                name={person.full_name}
                photo={'has_photo' in person && person.has_photo ? `/artists/${person.id}/photo/` : undefined}
              />
            }
            title={person.full_name}
            meta={
              'artist_count' in person
                ? `${person.artist_count} ta san'atkor`
                : isAdmin
                  ? (person.producer_name ?? 'Produsersiz')
                  : `Tushum ${formatMoney(person.gross_income)}`
            }
            side={
              person.outstanding !== undefined ? (
                <>
                  <Amount value={person.outstanding} unit={false} className="font-medium" />
                  <span className="text-xs text-muted">{isZero(person.outstanding) ? "qarz yo'q" : "to'lanishi kerak"}</span>
                </>
              ) : (
                <Amount value={person.net_profit} unit={false} className="font-medium" />
              )
            }
          />
        )}
      </ListView>
      {adding && <PersonDialog kind={kind} onClose={() => setAdding(false)} />}
    </Page>
  )
}

export const ArtistsPage = () => <PeoplePage kind="artists" />
export const ProducersPage = () => <PeoplePage kind="producers" />

function PhotoButton({ artist }: { artist: Artist }) {
  const input = useRef<HTMLInputElement>(null)
  const upload = useAction(
    (file: File) => {
      const body = new FormData()
      body.set('file', file)
      return api.post(`/artists/${artist.id}/photo/`, body)
    },
    { success: 'Rasm yangilandi' },
  )
  return (
    <>
      <input
        ref={input}
        type="file"
        hidden
        accept="image/jpeg,image/png,image/webp"
        onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) upload.mutate(file)
          event.target.value = ''
        }}
      />
      <Button variant="secondary" busy={upload.isPending} onClick={() => input.current?.click()}>
        <Camera className="size-4" /> Rasm
      </Button>
    </>
  )
}

function PersonPage({ kind }: { kind: Kind }) {
  const { id } = useParams()
  const can = useCan()
  const [editing, setEditing] = useState(false)
  const isArtist = kind === 'artists'
  const query = useGet<Person>(`/${kind}/${id}/`)
  const services = useList<Service>('/services/', { [isArtist ? 'artist' : 'producer']: id })
  const team = useList<Artist>('/artists/', { producer: id }, !isArtist)
  const canManage = can('PEOPLE_MANAGE')
  return (
    <Page title={query.data?.full_name ?? (isArtist ? "San'atkor" : 'Produser')} back={`/${kind}`}>
      <Async query={query}>
        {(person) => {
          const artist = isArtist ? (person as Artist) : undefined
          return (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <Avatar name={person.full_name} photo={artist?.has_photo ? `/artists/${artist.id}/photo/` : undefined} size="size-14" />
                {!person.is_active && <Badge label="Faol emas" tone="bad" />}
                {canManage && (
                  <>
                    <Button variant="secondary" onClick={() => setEditing(true)}>
                      <Pencil className="size-4" /> Tahrirlash
                    </Button>
                    {artist && <PhotoButton artist={artist} />}
                    {!person.telegram_id && person.is_active && <InviteButton path={`/${kind}/${person.id}/invite/`} />}
                  </>
                )}
              </div>
              {canManage && !person.telegram_id && (
                <Notice>Telegram hisobi bog'lanmagan. Xabarnoma ololmaydi va ilovaga kira olmaydi.</Notice>
              )}
              <StatGrid>
                <Stat label="Umumiy tushum" value={person.gross_income} />
                <Stat label="Umumiy xarajat" value={person.approved_expenses} />
                <Stat label="Sof foyda" value={person.net_profit} />
                {person.earned !== undefined && (
                  <>
                    <Stat label="Hisoblangan ulush" value={person.earned} />
                    <Stat label="To'langan" value={person.paid ?? '0'} />
                    <Stat label="Kutilayotgan to'lov" value={person.outstanding ?? '0'} />
                  </>
                )}
              </StatGrid>
              <Card title="Profil">
                <dl className="divide-y divide-line px-4 pb-2">
                  <Row label="Telefon">{person.phone || 'Kiritilmagan'}</Row>
                  {person.telegram_id && <Row label="Telegram ID">{person.telegram_id}</Row>}
                  {artist && <Row label="Produser">{artist.producer_name ?? 'Biriktirilmagan'}</Row>}
                  <Row label="Kelishilgan ulush">
                    {person.default_percentage ? formatPercent(person.default_percentage) : 'Umumiy standart'}
                  </Row>
                </dl>
              </Card>
              {!isArtist && (
                <section className="space-y-2">
                  <h2 className="font-semibold">Biriktirilgan san'atkorlar</h2>
                  <ListView query={team} empty={<Empty icon={MicVocal} title="San'atkor biriktirilmagan" />}>
                    {(member) => (
                      <ListItem
                        key={member.id}
                        to={`/artists/${member.id}`}
                        title={member.full_name}
                        side={<Amount value={member.gross_income} unit={false} />}
                      />
                    )}
                  </ListView>
                </section>
              )}
              <section className="space-y-2">
                <h2 className="font-semibold">Xizmatlar</h2>
                <ListView query={services} empty={<Empty icon={MicVocal} title="Hali xizmat yo'q" />}>
                  {(service) => <ServiceItem key={service.id} service={service} hideArtist={isArtist} />}
                </ListView>
              </section>
              {editing && <PersonDialog kind={kind} person={person} onClose={() => setEditing(false)} />}
            </div>
          )
        }}
      </Async>
    </Page>
  )
}

export const ArtistPage = () => <PersonPage kind="artists" />
export const ProducerPage = () => <PersonPage kind="producers" />
