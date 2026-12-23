interface WebApp {
  initData: string
  platform: string
  colorScheme: 'light' | 'dark'
  isVersionAtLeast: (version: string) => boolean
  ready: () => void
  expand: () => void
  openLink: (url: string) => void
  onEvent: (event: string, handler: () => void) => void
  downloadFile?: (params: { url: string; file_name: string }) => void
  BackButton: { show: () => void; hide: () => void; onClick: (h: () => void) => void; offClick: (h: () => void) => void }
}

declare global {
  interface Window {
    Telegram?: { WebApp?: WebApp }
  }
}

/** Router hash ni o'zgartirishidan oldin o'qiladi. SDK yuklanmasa ham kirish ishlaydi. */
const launchParams = new URLSearchParams(window.location.hash.slice(1))
const launchInitData = launchParams.get('tgWebAppData') ?? ''

export const loginToken = launchParams.get('token')
export const getInitData = (): string => launchInitData || window.Telegram?.WebApp?.initData || ''
export const isTelegram = (): boolean => getInitData() !== ''
/** SDK oddiy brauzerda ham yuklanadi, shuning uchun faqat Telegram ichida qaytariladi. */
export const webApp = (): WebApp | undefined => (isTelegram() ? window.Telegram?.WebApp : undefined)

/** SDK `async` yuklanadi, tayyor bo'lganda chaqiradi. */
export function whenReady(callback: (app: WebApp) => void): void {
  if (!isTelegram()) return
  const app = webApp()
  if (app) {
    callback(app)
    return
  }
  const script = document.querySelector<HTMLScriptElement>('script[src*="telegram-web-app"]')
  script?.addEventListener('load', () => {
    const loaded = webApp()
    if (loaded) callback(loaded)
  })
}

export function applyTheme(): void {
  const media = window.matchMedia('(prefers-color-scheme: dark)')
  const apply = (): void => {
    const app = webApp()
    const dark = app ? app.colorScheme === 'dark' : media.matches
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  }
  apply()
  media.addEventListener('change', apply)
  whenReady((app) => {
    app.ready()
    app.expand()
    app.onEvent('themeChanged', apply)
    apply()
  })
}

/** Telegram ichida oddiy yuklab olish ishlamaydi, shuning uchun qisqa muddatli havola uning o'ziga beriladi. */
export function openDownload(path: string, fileName: string): void {
  const url = new URL(path, window.location.origin).href
  const app = webApp()
  if (app?.isVersionAtLeast('8.0') && app.downloadFile) app.downloadFile({ url, file_name: fileName })
  else if (app) app.openLink(url)
  else window.location.assign(url)
}
