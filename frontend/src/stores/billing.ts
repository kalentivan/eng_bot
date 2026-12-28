import { defineStore } from 'pinia'
import { client, unwrap, type Schema } from '../api/client'
export const useBilling = defineStore('billing', {
  state: () => ({ status: null as Schema['BillingStatus'] | null, owner: '', error: '', busy: false }),
  actions: {
    clear() { this.status = null; this.owner = ''; this.error = ''; this.busy = false },
    async refresh(owner: string) {
      if (!owner) { this.clear(); return }
      if (this.owner !== owner) { this.clear(); this.owner = owner }
      if (this.busy) return
      this.busy = true; this.error = ''
      try {
        const status = unwrap(await client.GET('/api/v1/billing/status'))
        if (this.owner === owner) this.status = status
      } catch (e) { if (this.owner === owner) this.error = String(e) }
      finally { if (this.owner === owner) this.busy = false }
    },
  },
})
