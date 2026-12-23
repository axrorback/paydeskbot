import { useId, useState, type ReactNode } from 'react'
import { formatCompact, formatMoney, formatPeriod } from '../lib/format'
import type { SeriesPoint } from '../lib/types'
import { cx } from './ui'

/** Telefon eniga yaqin, shunda yozuvlar kichrayib ketmaydi. */
const WIDTH = 360
const HEIGHT = 190
const PAD = { top: 10, right: 4, bottom: 24, left: 52 }
const PLOT_W = WIDTH - PAD.left - PAD.right
const PLOT_H = HEIGHT - PAD.top - PAD.bottom

/** O'q uchun yumaloq qadamlar. Grafik balandligi aniq pul emas, taxminiy piksel, shuning uchun Number yetarli. */
export function niceTicks(min: number, max: number, count = 4): number[] {
  const span = max - min || 1
  const magnitude = 10 ** Math.floor(Math.log10(span / count))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => span / s <= count) ?? magnitude * 10
  const ticks = []
  for (let i = Math.floor(min / step); i <= Math.ceil(max / step); i++) ticks.push(i * step)
  return ticks
}

function Frame({
  points,
  granularity,
  scale,
  ticks,
  label,
  rows,
  children,
}: {
  points: SeriesPoint[]
  granularity: string
  scale: (value: number) => number
  ticks: number[]
  label: string
  rows: { name: string; swatch?: string; value: (point: SeriesPoint) => string }[]
  children: (active: number | null) => ReactNode
}) {
  const [active, setActive] = useState<number | null>(null)
  const id = useId()
  const band = PLOT_W / points.length
  const every = Math.ceil(points.length / 6)
  const point = active === null ? undefined : points[active]
  const center = active === null ? 0 : ((PAD.left + band * (active + 0.5)) / WIDTH) * 100

  return (
    <figure className="px-4 pb-4" aria-labelledby={id}>
      <figcaption id={id} className="sr-only">
        {label}
      </figcaption>
      <div className="relative" onPointerLeave={() => setActive(null)}>
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="block h-auto w-full touch-pan-y overflow-visible" aria-hidden>
          {ticks.map((tick) => (
            <g key={tick}>
              <line x1={PAD.left} x2={WIDTH - PAD.right} y1={scale(tick)} y2={scale(tick)} stroke="var(--line)" />
              <text x={PAD.left - 8} y={scale(tick) + 4} textAnchor="end" fontSize="11" fill="var(--muted)">
                {formatCompact(tick)}
              </text>
            </g>
          ))}
          {children(active)}
          {points.map((item, index) => (
            <g key={item.period}>
              {(points.length - 1 - index) % every === 0 && (
                <text
                  x={PAD.left + band * (index + 0.5)}
                  y={HEIGHT - 8}
                  textAnchor="middle"
                  fontSize="11"
                  fill="var(--muted)"
                >
                  {formatPeriod(item.period, granularity).replace(/ 20/, " '")}
                </text>
              )}
              <rect
                x={PAD.left + band * index}
                y={0}
                width={band}
                height={HEIGHT}
                fill="transparent"
                onPointerEnter={() => setActive(index)}
                onPointerDown={() => setActive(index)}
              />
            </g>
          ))}
        </svg>
        {point && (
          <div
            className={cx(
              'pointer-events-none absolute top-0 z-10 rounded-lg border bg-surface px-3 py-2 text-sm shadow-md',
              center > 55 && '-translate-x-full',
            )}
            style={{ left: `${center}%` }}
          >
            <div className="font-medium">{formatPeriod(point.period, granularity)}</div>
            {rows.map((row) => (
              <div key={row.name} className="flex items-center gap-2 whitespace-nowrap">
                {row.swatch && <Swatch color={row.swatch} />}
                <span className="text-muted">{row.name}</span>
                <span className="money ml-auto pl-3">{formatMoney(row.value(point))}</span>
              </div>
            ))}
          </div>
        )}
      </div>
      <details className="mt-1 text-sm">
        <summary className="inline-block py-1 text-muted hover:text-ink">Jadval ko'rinishi</summary>
        <div className="mt-1 max-h-64 overflow-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b text-left text-muted">
                <th className="py-1.5 font-normal">Davr</th>
                {rows.map((row) => (
                  <th key={row.name} className="py-1.5 pl-3 text-right font-normal">
                    {row.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {points.map((item) => (
                <tr key={item.period} className="border-b last:border-0">
                  <td className="py-1.5">{formatPeriod(item.period, granularity)}</td>
                  {rows.map((row) => (
                    <td key={row.name} className="money py-1.5 pl-3 text-right">
                      {formatMoney(row.value(item))}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  )
}

const Swatch = ({ color }: { color: string }) => (
  <span className="inline-block size-2.5 shrink-0 rounded-sm" style={{ background: color }} />
)

function makeScale(ticks: number[]): (value: number) => number {
  const low = ticks[0] ?? 0
  const high = ticks.at(-1) ?? 1
  return (value) => PAD.top + PLOT_H - ((value - low) / (high - low || 1)) * PLOT_H
}

/** Ustunning faqat ma'lumot tomoni yumaloq, nol chizig'i tomoni tekis. */
function column(x: number, width: number, zero: number, y: number): string {
  const height = Math.abs(zero - y)
  const r = Math.min(4, height, width / 2)
  const dir = y <= zero ? 1 : -1
  return `M${x},${zero}V${y + r * dir}Q${x},${y} ${x + r},${y}H${x + width - r}Q${x + width},${y} ${x + width},${y + r * dir}V${zero}Z`
}

export function IncomeExpenseChart({ points, granularity = 'month' }: { points: SeriesPoint[]; granularity?: string }) {
  const values = points.flatMap((p) => [Number(p.income), Number(p.expenses)])
  const ticks = niceTicks(Math.min(0, ...values), Math.max(0, ...values))
  const scale = makeScale(ticks)
  const band = PLOT_W / points.length
  const width = Math.max(1, Math.min(14, (band - 6) / 2))
  return (
    <>
      <div className="flex gap-4 px-4 pb-2 text-sm text-muted">
        <span className="flex items-center gap-1.5"><Swatch color="var(--income)" /> Tushum</span>
        <span className="flex items-center gap-1.5"><Swatch color="var(--expense)" /> Xarajat</span>
      </div>
      <Frame
        {...{ points, granularity, scale, ticks }}
        label="Tushum va xarajatlar davrlar bo'yicha"
        rows={[
          { name: 'Tushum', swatch: 'var(--income)', value: (p) => p.income },
          { name: 'Xarajat', swatch: 'var(--expense)', value: (p) => p.expenses },
        ]}
      >
        {(active) =>
          points.map((point, index) => {
            const middle = PAD.left + band * (index + 0.5)
            return (
              <g key={point.period} opacity={active === null || active === index ? 1 : 0.45}>
                {Number(point.income) !== 0 && (
                  <path d={column(middle - width - 1, width, scale(0), scale(Number(point.income)))} fill="var(--income)" />
                )}
                {Number(point.expenses) !== 0 && (
                  <path d={column(middle + 1, width, scale(0), scale(Number(point.expenses)))} fill="var(--expense)" />
                )}
              </g>
            )
          })
        }
      </Frame>
    </>
  )
}

export function NetProfitChart({ points, granularity = 'month' }: { points: SeriesPoint[]; granularity?: string }) {
  const values = points.map((p) => Number(p.net))
  const ticks = niceTicks(Math.min(0, ...values), Math.max(0, ...values))
  const scale = makeScale(ticks)
  const band = PLOT_W / points.length
  const xy = values.map((value, index) => [PAD.left + band * (index + 0.5), scale(value)] as const)
  const line = xy.map(([x, y], index) => `${index ? 'L' : 'M'}${x},${y}`).join('')
  const first = xy[0]
  const last = xy.at(-1)
  return (
    <Frame
      {...{ points, granularity, scale, ticks }}
      label="Sof foyda dinamikasi"
      rows={[{ name: 'Sof foyda', value: (p) => p.net }]}
    >
      {(active) => {
        const marker = active === null ? last : xy[active]
        return (
          <>
            {first && last && <path d={`${line}L${last[0]},${scale(0)}L${first[0]},${scale(0)}Z`} fill="var(--income)" opacity="0.1" />}
            <path d={line} fill="none" stroke="var(--income)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            {active !== null && marker && (
              <line x1={marker[0]} x2={marker[0]} y1={PAD.top} y2={PAD.top + PLOT_H} stroke="var(--muted)" />
            )}
            {marker && <circle cx={marker[0]} cy={marker[1]} r="4" fill="var(--income)" stroke="var(--surface)" strokeWidth="2" />}
          </>
        )
      }}
    </Frame>
  )
}

export function BarList({ items }: { items: { key: string | number; name: string; value: string; hint?: string }[] }) {
  const max = Math.max(1, ...items.map((item) => Number(item.value)))
  return (
    <ul className="space-y-3 px-4 pt-1 pb-4">
      {items.map((item) => (
        <li key={item.key}>
          <div className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 truncate">
              {item.name}
              {item.hint && <span className="text-sm text-muted"> · {item.hint}</span>}
            </span>
            <span className="money text-sm font-medium">{formatMoney(item.value)}</span>
          </div>
          <div className="mt-1 h-2">
            <div
              className="h-full rounded-r bg-income"
              style={{ width: `${Math.max(0, (Number(item.value) / max) * 100)}%`, minWidth: 2 }}
            />
          </div>
        </li>
      ))}
    </ul>
  )
}
