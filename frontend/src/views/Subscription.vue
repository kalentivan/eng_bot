<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import { useAuth } from '../stores/auth'
import { useBilling } from '../stores/billing'
const auth = useAuth(), billing = useBilling()
const plans = ref<Schema['Plan'][]>([]), order = ref<Schema['OrderView'] | null>(null)
const busy = ref(false), error = ref('')
const mayBuy = computed(() => Boolean(billing.status?.can_purchase && auth.user?.channel !== 'telegram'))
const orderKey = () => 'eng_subscription_order:' + auth.user?.id
const requestKey = (code: string) => 'eng_subscription_request:' + auth.user?.id + ':' + code
const date = (value?: string | null) => value ? new Date(value).toLocaleDateString('ru-RU', {day:'numeric', month:'long', year:'numeric'}) : '—'
const rub = (amount: number) => new Intl.NumberFormat('ru-RU', {style:'currency', currency:'RUB', maximumFractionDigits:0}).format(amount/100)
let timer: ReturnType<typeof setInterval> | undefined
let checks = 0

async function refreshOrder() {
  const id = sessionStorage.getItem(orderKey())
  if (!id || !mayBuy.value) return
  try {
    order.value = unwrap(await client.GET('/api/v1/billing/orders/{order_id}', {params:{path:{order_id:id}}}))
    if(order.value.status !== 'pending') {
      sessionStorage.removeItem(requestKey(order.value.plan_code))
      if(timer) clearInterval(timer)
      await billing.refresh(auth.user?.id || '')
    }
  } catch(e) { error.value = String(e) }
}
function redirectToPayment(url: string | null | undefined) {
  if(!url) throw new Error('Ссылка на оплату недоступна')
  const target = new URL(url)
  if(target.protocol !== 'https:' || target.hostname !== 'auth.robokassa.ru') throw new Error('Неверный адрес платёжной формы')
  window.location.assign(target.href)
}
async function purchase(plan: Schema['Plan']) {
  busy.value = true; error.value = ''
  try {
    let requestId = sessionStorage.getItem(requestKey(plan.code))
    if(!requestId) {
      requestId = crypto.randomUUID()
      sessionStorage.setItem(requestKey(plan.code),requestId)
    }
    const result = unwrap(await client.POST('/api/v1/billing/orders', {body:{plan_code:plan.code,request_id:requestId}}))
    sessionStorage.setItem(orderKey(), result.id)
    order.value = result
    if(result.status === 'pending') redirectToPayment(result.checkout_url)
    else { sessionStorage.removeItem(requestKey(plan.code)); await billing.refresh(auth.user?.id || '') }
  } catch(e) { error.value = String(e) }
  finally { busy.value = false }
}
onMounted(async()=>{
  if (!mayBuy.value) return
  try { plans.value = unwrap(await client.GET('/api/v1/billing/plans')) }
  catch(e) { error.value = String(e) }
  await refreshOrder()
  if (order.value?.status === 'pending') timer = setInterval(()=>{
    if(++checks > 15) { if(timer) clearInterval(timer); return }
    void refreshOrder()
  },4000)
})
onUnmounted(()=>{if(timer)clearInterval(timer)})
</script>
<template>
  <div class="page-title"><h1>Подписка</h1></div>
  <article class="card" v-if="billing.status?.enabled">
    <h2>{{ billing.status.allowed ? (billing.status.state === 'trial' ? 'Пробный период' : 'Подписка активна') : 'Доступ завершён' }}</h2>
    <p>Доступ до {{date(billing.status.access_until)}}. Ваш прогресс и словарь сохраняются.</p>
  </article>
  <article class="card" v-else><p>Тренажёр пока доступен бесплатно.</p></article>
  <template v-if="mayBuy">
    <article v-if="order" class="card" role="status">
      <h2>{{order.status==='paid'?'Оплата подтверждена':order.status==='refunded'?'Платёж возвращён':'Ожидаем подтверждение платежа'}}</h2>
      <p>{{rub(order.amount_kopecks)}}</p>
      <div v-if="order.status==='pending'" class="actions">
        <button class="secondary" @click="refreshOrder()">Проверить оплату</button>
        <button class="secondary" @click="redirectToPayment(order.checkout_url)">Продолжить оплату</button>
      </div>
    </article>
    <p>7 дней бесплатно. Выберите период доступа. Автоматического списания нет: продление только по вашему решению.</p>
    <div class="plan-grid">
      <article v-for="plan in plans" :key="plan.code" class="card plan-card" :class="{featured:plan.code==='two_months'}">
        <h2>{{plan.title}}</h2>
        <strong class="plan-price">{{rub(plan.amount_kopecks)}}</strong>
        <p>{{rub(Math.round(plan.amount_kopecks/plan.months))}} / мес.</p>
        <button class="primary" :disabled="busy" @click="purchase(plan)">Оплатить {{rub(plan.amount_kopecks)}}</button>
      </article>
    </div>
    <p class="billing-note">Платёжная форма Robokassa откроется отдельно. Доступ продлевается только после подтверждения платежа.</p>
  </template>
  <p v-if="error" class="error" role="alert">{{error}}</p>
</template>
