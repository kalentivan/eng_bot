type TelegramApp = {
  initData: string
  ready(): void
  expand(): void
  colorScheme?: 'light' | 'dark'
  onEvent?(name: string, handler: () => void): void
}
declare global { interface Window { Telegram?: { WebApp?: TelegramApp } } }

const app = () => window.Telegram?.WebApp
export function initTelegram() {
  const tg = app()
  if (!tg?.initData) return
  const theme = () => { document.documentElement.dataset.theme = tg.colorScheme || 'light' }
  theme()
  tg.onEvent?.('themeChanged', theme)
  tg.ready()
  tg.expand()
}
export const telegramInitData = () => app()?.initData || ''
