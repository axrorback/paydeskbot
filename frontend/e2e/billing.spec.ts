import { randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { expectNoOverflow, openAs, totp } from './helpers'

const sum = (text: string) => new RegExp(text.replaceAll(' ', '\\s'))

async function choose(page: Page, label: string, option: string): Promise<void> {
  await page.getByRole('button', { name: label }).click()
  const dialog = page.getByRole('dialog', { name: label.replace(' (ixtiyoriy)', ''), exact: true })
  await dialog.getByRole('searchbox').fill(option)
  await dialog.getByRole('button', { name: option }).click()
}

async function confirm(page: Page, button: string, dialogTitle: string, confirmLabel = button): Promise<void> {
  await page.getByRole('main').getByRole('button', { name: button, exact: true }).click()
  await page.getByRole('dialog', { name: dialogTitle }).getByRole('button', { name: confirmLabel, exact: true }).click()
  await expect(page.getByRole('dialog')).toBeHidden()
}

test("to'liq hisob-kitob: xizmatdan to'lovgacha", async ({ browser }, info) => {
  const mark = `${info.project.name} ${randomInt(100_000)}`
  const [artistId, producerId] = [randomInt(1e9, 2e9), randomInt(2e9, 3e9)]
  const [artist, producer, title] = [`Aziza ${mark}`, `Botir ${mark}`, `Karimovlar to'yi ${mark}`]

  const { page, errors } = await openAs(browser, Number(process.env.E2E_ADMIN_ID) + (info.project.name === 'mobile' ? 0 : 1))

  await test.step('administrator ikki bosqichli tasdiqlashdan o\'tadi', async () => {
    const secret = (await page.locator('code').innerText()).trim()
    await page.getByLabel('Kod').fill(totp(secret))
    await page.getByRole('button', { name: 'Tasdiqlash' }).click()
    await expect(page.getByRole('heading', { name: 'Asosiy' })).toBeVisible()
  })

  await test.step("produser va san'atkor qo'shiladi", async () => {
    await page.goto('/producers')
    await page.getByRole('button', { name: 'Produser', exact: true }).click()
    await page.getByLabel('Ism familiya').fill(producer)
    await page.getByLabel('Telegram ID').fill(String(producerId))
    await page.getByRole('button', { name: 'Saqlash' }).click()
    await expect(page.getByRole('link', { name: producer })).toBeVisible()

    await page.goto('/artists')
    await page.getByRole('button', { name: "San'atkor", exact: true }).click()
    await page.getByLabel('Ism familiya').fill(artist)
    await page.getByLabel('Telegram ID').fill(String(artistId))
    await choose(page, 'Produser (ixtiyoriy)', producer)
    await page.getByRole('button', { name: 'Saqlash' }).click()
    await expect(page.getByRole('link', { name: artist })).toBeVisible()
  })

  await test.step('xizmat yaratiladi, forma xatolarni aytadi', async () => {
    await page.goto('/services/new')
    await page.getByRole('button', { name: "Xizmatni qo'shish" }).click()
    await expect(page.getByText("San'atkorni tanlang")).toBeVisible()
    await choose(page, "San'atkor", artist)
    await expect(page.getByText(/komissiya 10%, san'atkor 60%, produser 40%/)).toBeVisible()
    await page.getByLabel('Xizmat nomi').fill(title)
    await page.getByLabel('Kelishilgan summa').fill('10000000')
    await page.getByLabel('Buyurtmachi', { exact: true }).fill('Karimov Anvar')
    await page.getByRole('button', { name: "Xizmatni qo'shish" }).click()
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    await expectNoOverflow(page)
  })
  const serviceUrl = new URL(page.url()).pathname

  await test.step('tushum kiritiladi', async () => {
    await page.getByRole('button', { name: 'Tushum', exact: true }).click()
    await page.getByLabel('Summa, UZS').fill('10000000')
    await page.getByRole('button', { name: 'Tushumni saqlash' }).click()
    await expect(page.getByText('Tushum kiritildi')).toBeVisible()
  })

  await test.step('administrator va produser xarajat kiritadi', async () => {
    await page.getByRole('button', { name: 'Xarajat', exact: true }).click()
    await page.getByLabel('Nima uchun').fill('Sozandalar')
    await page.getByLabel('Summa, UZS').fill('1500000')
    await page.getByRole('button', { name: 'Xarajatni saqlash' }).click()
    await expect(page.getByRole('dialog')).toBeHidden()

    const other = await openAs(browser, producerId, serviceUrl)
    await other.page.getByRole('button', { name: 'Xarajat', exact: true }).click()
    await other.page.getByLabel('Nima uchun').fill('Avtobus')
    await other.page.getByLabel('Summa, UZS').fill('500000')
    await other.page.getByRole('button', { name: 'Xarajatni saqlash' }).click()
    await expect(other.page.getByText('Kutilmoqda')).toBeVisible()
    await expect(other.page.getByRole('button', { name: 'Yakunlash' })).toBeHidden()
    expect(other.errors).toEqual([])
    await other.page.context().close()

    await page.reload()
    await expect(page.getByText('1 ta xarajat tasdiqlanmagan')).toBeVisible()
    await page.getByRole('button', { name: /Avtobus/ }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Tasdiqlash' }).click()
    await expect(page.getByText('1 ta xarajat tasdiqlanmagan')).toBeHidden()
  })

  await test.step('hisob-kitob tasdiqlanadi', async () => {
    await confirm(page, 'Yakunlash', 'Xizmatni yakunlash')
    await confirm(page, 'Hisob-kitobga yuborish', 'Hisob-kitobga yuborish')
    await confirm(page, 'Hisob-kitobni tasdiqlash', 'Hisob-kitobni tasdiqlash', 'Tasdiqlash')
    await expect(page.getByText('Hisob-kitob qilingan')).toBeVisible()
    await expect(page.getByText(sum('8 000 000')).first()).toBeVisible()
    await expect(page.getByText(sum('800 000 UZS')).first()).toBeVisible()
    await expect(page.getByText(sum('4 320 000')).first()).toBeVisible()
    await expect(page.getByText(sum('2 880 000')).first()).toBeVisible()
  })

  await test.step("qisman to'lov qoldiqni kamaytiradi", async () => {
    await page.getByRole('listitem').filter({ hasText: artist }).getByRole('button', { name: "To'lash" }).click()
    await page.getByLabel('Summa, UZS').fill('2000000')
    await page.getByRole('button', { name: "To'lovni saqlash" }).click()
    await expect(page.getByText(sum('2 320 000')).first()).toBeVisible()
    await expect(page.getByText('Qisman').first()).toBeVisible()
    await expectNoOverflow(page)
  })

  await test.step("san'atkor faqat o'z ulushini ko'radi", async () => {
    const own = await openAs(browser, artistId)
    await expect(own.page.getByText("Olishim kerak bo'lgan pul")).toBeVisible()
    await expect(own.page.getByText(sum('2 320 000')).first()).toBeVisible()
    await expect(own.page.getByText(/Komissiya/)).toBeHidden()
    await expectNoOverflow(own.page)
    await own.page.goto('/producers')
    await expect(own.page.getByText('Sahifa topilmadi')).toBeVisible()
    expect(own.errors).toEqual([])
    await own.page.context().close()
  })

  await test.step('hisobot yuklab olinadi va barcha sahifalar ochiladi', async () => {
    await page.goto('/reports')
    const download = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Excel' }).click()
    expect((await download).suggestedFilename()).toMatch(/\.xlsx$/)
    for (const path of ['/', '/services', '/expenses', '/finance', '/transactions', '/reports', '/artists', '/producers', '/notifications', '/settings', '/settings/users', '/settings/audit', '/profile']) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.waitForLoadState('networkidle')
      await expect(page.getByRole('alert')).toBeHidden()
      await expectNoOverflow(page)
    }
  })
  expect(errors).toEqual([])
})
