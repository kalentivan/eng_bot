<script setup lang="ts">
import { computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuth } from './stores/auth'
import { useBilling } from './stores/billing'
const auth = useAuth(), billing = useBilling(), route = useRoute()
const expire = () => { auth.clear(); billing.clear(); auth.error = 'Сессия истекла. Войдите снова.' }
const refreshBilling = () => auth.user ? void billing.refresh(auth.user.id) : billing.clear()
const showPaywall = computed(()=>billing.status?.enabled && !billing.status.allowed && !['/profile','/progress','/subscription'].includes(route.path))
const date = (value?: string | null) => value ? new Date(value).toLocaleDateString('ru-RU', {day:'numeric',month:'long'}) : ''
let timer: ReturnType<typeof setInterval> | undefined
watch(()=>auth.user?.id, refreshBilling)
watch(()=>route.fullPath, refreshBilling)
onMounted(() => {
  window.addEventListener('session-expired', expire)
  window.addEventListener('subscription-required', refreshBilling)
  timer=setInterval(refreshBilling, 30000)
  void auth.restore()
})
onUnmounted(() => {
  window.removeEventListener('session-expired', expire)
  window.removeEventListener('subscription-required', refreshBilling)
  if(timer)clearInterval(timer)
})
</script>
<template>
  <header class="topbar"><RouterLink to="/" class="wordmark"><span class="logo">Aa</span> English / <span>с нуля</span></RouterLink><span v-if="auth.user" class="user">{{ auth.user.name }}</span></header>
  <main class="main">
    <article v-if="auth.busy" class="card" role="status">Загрузка…</article>
    <article v-else-if="!auth.user" class="hero login">
      <span class="eyebrow">АНГЛИЙСКИЙ НА КАЖДЫЙ ДЕНЬ</span><h1>Учить английский<br>маленькими шагами.</h1>
      <p>16 уроков, упражнения и словарь с личными ассоциациями.</p>
      <p v-if="auth.error" class="error" role="alert">{{ auth.error }}</p>
      <a v-if="auth.webLogin" class="primary" href="/api/v1/auth/web/start">Войти через Telegram</a>
      <button v-if="auth.dev" class="primary" @click="auth.loginDev()">Войти в демо</button>
      <p v-if="!auth.webLogin && !auth.dev">Для входа откройте приложение через Telegram-бота.</p>
      <button class="secondary" @click="auth.restore()">Повторить подключение</button>
    </article>
    <article v-else-if="!billing.status" class="card" role="status">
      <p v-if="billing.error" class="error">{{billing.error}}</p>
      <button v-if="billing.error" class="secondary" @click="refreshBilling()">Повторить проверку доступа</button>
      <p v-else>Проверяем доступ…</p>
    </article>
    <template v-else>
      <div v-if="billing.status.enabled && billing.status.allowed" class="billing-banner">
        <span>{{billing.status.state==='trial'?'Пробный период':'Подписка'}} до {{date(billing.status.access_until)}}</span>
        <RouterLink v-if="billing.status.can_purchase && route.path!=='/subscription'" to="/subscription">Подписка</RouterLink>
      </div>
      <article v-if="showPaywall" class="card paywall">
        <h1>Срок доступа истёк</h1><p>Ваши результаты и личный словарь сохранены.</p>
        <RouterLink v-if="billing.status.can_purchase" class="primary" to="/subscription">Выбрать тариф</RouterLink>
        <RouterLink class="secondary" to="/progress">Моя статистика</RouterLink>
      </article>
      <RouterView v-else />
    </template>
  </main>
  <nav v-if="auth.user" aria-label="Основная навигация" class="nav">
    <RouterLink to="/">Главная</RouterLink><RouterLink to="/lessons">Уроки</RouterLink><RouterLink to="/words">Словарь</RouterLink><RouterLink to="/training">Практика</RouterLink><RouterLink to="/progress">Статистика</RouterLink><RouterLink to="/profile">Профиль</RouterLink>
  </nav>
</template>
