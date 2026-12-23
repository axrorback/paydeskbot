import { createHmac } from 'node:crypto'
import { expect, type Browser, type Page } from '@playwright/test'

const BOT_TOKEN = process.env.TELEGRAM_BOT_TOKEN ?? ''

/** Telegram ilovasi beradigan imzolangan initData ning aynan o'zi. */
export function launchUrl(telegramId: number, path = '/'): string {
  const fields: Record<string, string> = {
    auth_date: String(Math.floor(Date.now() / 1000)),
    query_id: 'e2e',
    user: JSON.stringify({ id: telegramId, username: `u${telegramId}` }),
  }
  const check = Object.keys(fields).sort().map((key) => `${key}=${fields[key]}`).join('\n')
  const secret = createHmac('sha256', 'WebAppData').update(BOT_TOKEN).digest()
  const hash = createHmac('sha256', secret).update(check).digest('hex')
  const initData = new URLSearchParams({ ...fields, hash }).toString()
  return `${path}#${new URLSearchParams({ tgWebAppData: initData })}`
}

export function totp(secret: string, now = Date.now()): string {
  const bits = [...secret].map((c) => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0')).join('')
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(now / 30_000)))
  const digest = createHmac('sha1', key).update(counter).digest()
  const offset = (digest.at(-1) ?? 0) & 15
  return String((digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000).padStart(6, '0')
}

/** Har bir foydalanuvchi alohida brauzer konteksti. Konsol xatolari testni yiqitadi. */
export async function openAs(browser: Browser, telegramId: number, path = '/'): Promise<{ page: Page; errors: string[] }> {
  const context = await browser.newContext()
  await context.route('https://telegram.org/**', (route) => route.fulfill({ contentType: 'text/javascript', body: '' }))
  const page = await context.newPage()
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(`${message.text()} ${message.location().url}`) })
  await page.goto(launchUrl(telegramId, path))
  return { page, errors }
}

export async function expectNoOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(overflow, `${page.url()} gorizontal siljiydi`).toBeLessThanOrEqual(0)
}
