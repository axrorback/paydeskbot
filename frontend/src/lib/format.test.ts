import { describe, expect, it } from 'vitest'
import { complementPercent, formatCompact, formatDate, formatMoney, formatPercent, isNegative, isZero } from './format'

const plain = (text: string) => text.replaceAll('\u00a0', ' ')

describe('pul', () => {
  it.each([
    ['4320000.00', '4 320 000 UZS'],
    ['0.00', '0 UZS'],
    ['-800000.00', '−800 000 UZS'],
    ['-0.00', '0 UZS'],
    // Number bu qiymatni yaxlitlab yuborardi.
    ['9007199254740993.00', '9 007 199 254 740 993 UZS'],
  ])('%s', (value, expected) => expect(plain(formatMoney(value))).toBe(expected))

  it('nol va manfiyni ajratadi', () => {
    expect([isZero('0.00'), isZero('-0.00'), isZero('0.10')]).toEqual([true, true, false])
    expect([isNegative('-0.00'), isNegative('-1.00')]).toEqual([false, true])
  })

  it("o'q yozuvini qisqartiradi", () => {
    expect([0, 950, 2500, 4_320_000, -1e9].map((v) => plain(formatCompact(v)))).toEqual(['0', '950', '2,5 ming', '4,3 mln', '−1 mlrd'])
  })
})

it('foiz', () => {
  expect(['60.00', '12.50', '100', '10'].map(formatPercent)).toEqual(['60%', '12,5%', '100%', '10%'])
  expect(['60', '33.33', '0', '100', '101', '', 'a'].map(complementPercent)).toEqual(['40', '66.67', '100', '0', null, null, null])
})

it('sana', () => expect(formatDate('2026-12-25')).toBe('25-dekabr 2026'))
