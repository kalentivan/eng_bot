import { defineStore } from 'pinia'
import { client, setToken, unwrap, type Schema } from '../api/client'
import { telegramInitData } from '../platform/telegram'

export const useAuth = defineStore('auth', {
  state: () => ({ user: null as Schema['UserView'] | null, busy: true, error: '', dev: false }),
  actions: {
    async restore() {
      this.busy = true
      this.error = ''
      try {
        this.dev = Boolean(unwrap(await client.GET('/api/v1/config')).dev_auth)
        const old = sessionStorage.getItem('access_token')
        if (old) {
          setToken(old)
          try { this.user = unwrap(await client.GET('/api/v1/auth/me')); return }
          catch { this.clear() }
        }
        const init = telegramInitData()
        if (init) this.save(unwrap(await client.POST('/api/v1/auth/telegram', {body: {init_data: init}})))
      } catch (e) { this.error = String(e) }
      finally { this.busy = false }
    },
    save(session: Schema['Session']) {
      setToken(session.access_token)
      sessionStorage.setItem('access_token', session.access_token)
      this.user = session.user
    },
    clear() {
      setToken('')
      sessionStorage.removeItem('access_token')
      this.user = null
    },
    async loginDev() {
      this.busy = true
      this.error = ''
      try {
        let device = localStorage.getItem('eng_dev_device')
        if (!device) { device = crypto.randomUUID(); localStorage.setItem('eng_dev_device', device) }
        this.save(unwrap(await client.POST('/api/v1/auth/dev', {body: {device_id: device}})))
      } catch(e) { this.error = String(e) }
      finally { this.busy = false }
    },
  },
})
