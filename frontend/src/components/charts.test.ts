import { expect, it } from 'vitest'
import { niceTicks } from './charts'

it.each([
  [0, 10_000_000],
  [-3_000_000, 8_000_000],
  [0, 0],
  [0, 1],
])("o'q %d dan %d gacha qiymatlarni to'liq qamraydi", (min, max) => {
  const ticks = niceTicks(min, max)
  expect(ticks[0]).toBeLessThanOrEqual(min)
  expect(ticks.at(-1)).toBeGreaterThanOrEqual(max)
  expect(ticks).toContain(0)
  expect(ticks.length).toBeLessThanOrEqual(6)
})
