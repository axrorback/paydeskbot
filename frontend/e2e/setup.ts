import { execFileSync } from 'node:child_process'

/** Har bir loyihaga alohida administrator: bitta 2FA kod ikki marta o'tmaydi. */
export default function setup(): void {
  const python = process.env.E2E_PYTHON ?? 'python'
  for (const offset of [0, 1]) {
    const telegramId = String(Number(process.env.E2E_ADMIN_ID) + offset)
    execFileSync(python, ['manage.py', 'create_admin', '--telegram-id', telegramId, '--name', `Bosh Admin ${offset + 1}`], {
      cwd: '../backend',
    })
  }
}
