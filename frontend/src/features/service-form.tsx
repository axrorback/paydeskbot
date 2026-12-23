import { useNavigate, useParams } from 'react-router'
import { MoneyField, PercentField, REQUIRED, SelectField, TextArea, TextField, Toggle, useForm } from '../components/form'
import { Picker } from '../components/picker'
import { Async, Button, Card, Page } from '../components/ui'
import { api } from '../lib/api'
import { complementPercent, formatPercent, today, trimPercent } from '../lib/format'
import { options, SERVICE_TYPE } from '../lib/labels'
import { useAction, useGet } from '../lib/queries'
import type { Artist, Producer, ServiceDetail, Terms } from '../lib/types'

interface Values extends Record<string, unknown> {
  artist: number | null
  artist_name: string
  producer: number | null
  producer_name: string
  service_type: string
  title: string
  client_name: string
  client_phone: string
  event_date: string
  location: string
  agreed_amount: string
  notes: string
  custom: boolean
  admin_percentage: string
  artist_percentage: string
  confirm: boolean
}

const EMPTY: Values = {
  artist: null,
  artist_name: '',
  producer: null,
  producer_name: '',
  service_type: 'WEDDING',
  title: '',
  client_name: '',
  client_phone: '',
  event_date: today(),
  location: '',
  agreed_amount: '',
  notes: '',
  custom: false,
  admin_percentage: '',
  artist_percentage: '',
  confirm: true,
}

const fromService = (service: ServiceDetail): Values => ({
  ...EMPTY,
  artist: service.artist,
  artist_name: service.artist_name,
  producer: service.producer,
  producer_name: service.producer_name ?? '',
  service_type: service.service_type,
  title: service.title,
  client_name: service.client_name,
  client_phone: service.client_phone,
  event_date: service.event_date,
  location: service.location,
  agreed_amount: service.agreed_amount.split('.')[0] ?? '',
  notes: service.notes,
  custom: true,
  admin_percentage: trimPercent(service.admin_percentage ?? ''),
  artist_percentage: trimPercent(service.artist_percentage),
})

function validate(values: Values): Partial<Record<keyof Values, string>> {
  const wrongPercent = (value: string) =>
    values.custom && complementPercent(value) === null ? "0 dan 100 gacha son kiriting" : undefined
  return {
    artist: values.artist ? undefined : "San'atkorni tanlang",
    title: values.title.trim() ? undefined : REQUIRED,
    client_name: values.client_name.trim() ? undefined : REQUIRED,
    event_date: values.event_date ? undefined : REQUIRED,
    agreed_amount: values.agreed_amount ? undefined : 'Summani kiriting',
    client_phone: /^(\+?\d{9,15})?$/.test(values.client_phone) ? undefined : "+998901234567 ko'rinishida yozing",
    admin_percentage: wrongPercent(values.admin_percentage),
    artist_percentage:
      values.custom && !values.producer && values.artist_percentage !== '100'
        ? "Produser tanlanmagan bo'lsa san'atkor ulushi 100%"
        : wrongPercent(values.artist_percentage),
  }
}

const toBody = (values: Values) => ({
  artist: values.artist,
  producer: values.producer,
  service_type: values.service_type,
  title: values.title.trim(),
  client_name: values.client_name.trim(),
  client_phone: values.client_phone,
  event_date: values.event_date,
  location: values.location.trim(),
  agreed_amount: values.agreed_amount,
  notes: values.notes.trim(),
  ...(values.custom && {
    admin_percentage: values.admin_percentage,
    artist_percentage: values.artist_percentage,
  }),
})

function ServiceForm({ service }: { service?: ServiceDetail }) {
  const navigate = useNavigate()
  const form = useForm<Values>(service ? fromService(service) : EMPTY, validate)
  const { values, set, bind } = form
  const agreement = useGet<Terms>('/agreements/', { artist: values.artist, producer: values.producer }, values.artist !== null)
  const save = useAction(
    (data: Values, key) =>
      service
        ? api.patch<ServiceDetail>(`/services/${service.id}/`, toBody(data))
        : api.post<ServiceDetail>('/services/', { ...toBody(data), confirm: data.confirm }, key),
    {
      success: service ? "O'zgarishlar saqlandi" : "Xizmat qo'shildi",
      onSuccess: (saved) => void navigate(`/services/${saved.id}`, { replace: true }),
      onError: form.applyServerError,
    },
  )
  const chooseProducer = (producer: Pick<Producer, 'id' | 'full_name'> | null) => {
    set('producer', producer?.id ?? null)
    set('producer_name', producer?.full_name ?? '')
    if (values.custom && !producer) set('artist_percentage', '100')
  }
  const terms = agreement.data

  return (
    <form onSubmit={form.submit((data) => save.mutate(data))} className="space-y-4" noValidate>
      <Card className="grid gap-4 p-4 sm:grid-cols-2">
        <Picker<Artist>
          label="San'atkor"
          required
          path="/artists/"
          params={{ is_active: true }}
          text={(artist) => ({ title: artist.full_name, meta: artist.producer_name ?? 'Produsersiz' })}
          selected={values.artist_name}
          error={form.errors.artist}
          onSelect={(artist) => {
            if (!artist) return
            set('artist', artist.id)
            set('artist_name', artist.full_name)
            chooseProducer(artist.producer ? { id: artist.producer, full_name: artist.producer_name ?? '' } : null)
          }}
        />
        <Picker<Producer>
          label="Produser"
          path="/producers/"
          params={{ is_active: true }}
          text={(producer) => ({ title: producer.full_name })}
          selected={values.producer_name}
          clearLabel="Produsersiz"
          error={form.errors.producer}
          onSelect={chooseProducer}
        />
        <SelectField label="Xizmat turi" required options={options(SERVICE_TYPE)} {...bind('service_type')} />
        <TextField label="Xizmat nomi" required maxLength={200} placeholder="Karimovlar to'yi" {...bind('title')} />
        <TextField label="Tadbir sanasi" required type="date" {...bind('event_date')} />
        <MoneyField label="Kelishilgan summa, UZS" required {...bind('agreed_amount')} />
        <TextField label="Buyurtmachi" required maxLength={150} {...bind('client_name')} />
        <TextField label="Buyurtmachi telefoni" type="tel" inputMode="tel" placeholder="+998901234567" {...bind('client_phone')} />
        <div className="sm:col-span-2">
          <TextField label="Manzil" maxLength={300} {...bind('location')} />
        </div>
        <div className="sm:col-span-2">
          <TextArea label="Izoh" maxLength={4000} {...bind('notes')} />
        </div>
      </Card>

      <Card title="Foyda taqsimoti" className="pb-3">
        <div className="space-y-3 px-4">
          {!service && (
            <Toggle
              label="Bu xizmat uchun alohida kelishuv"
              hint={
                terms
                  ? `Standart: komissiya ${formatPercent(terms.admin_percentage)}, san'atkor ${formatPercent(terms.artist_percentage)}, produser ${formatPercent(terms.producer_percentage)}`
                  : "San'atkor tanlangach standart foizlar ko'rinadi"
              }
              checked={values.custom}
              onChange={(custom) => {
                set('custom', custom)
                if (custom && terms) {
                  set('admin_percentage', trimPercent(terms.admin_percentage))
                  set('artist_percentage', trimPercent(terms.artist_percentage))
                }
              }}
            />
          )}
          {values.custom && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <PercentField label="Komissiya, %" required {...bind('admin_percentage')} />
              <PercentField label="San'atkor, %" required {...bind('artist_percentage')} />
              <div>
                <span className="mb-1 block text-sm font-medium">Produser, %</span>
                <output className="flex min-h-11 items-center rounded-lg bg-sunken px-3">
                  {complementPercent(values.artist_percentage) ?? '–'}
                </output>
              </div>
            </div>
          )}
          {!service && (
            <Toggle
              label="Darhol tasdiqlash"
              hint="San'atkor va produserga xabar boradi. O'chirilsa qoralama bo'lib saqlanadi."
              checked={values.confirm}
              onChange={(confirm) => set('confirm', confirm)}
            />
          )}
        </div>
      </Card>
      <Button type="submit" busy={save.isPending} className="w-full sm:w-auto sm:min-w-56">
        {service ? 'Saqlash' : "Xizmatni qo'shish"}
      </Button>
    </form>
  )
}

export const NewServicePage = () => (
  <Page title="Yangi xizmat" back="/services">
    <ServiceForm />
  </Page>
)

export function EditServicePage() {
  const { id } = useParams()
  const query = useGet<ServiceDetail>(`/services/${id}/`)
  return (
    <Page title="Xizmatni tahrirlash" back={`/services/${id}`}>
      <Async query={query}>{(service) => <ServiceForm key={service.id} service={service} />}</Async>
    </Page>
  )
}
