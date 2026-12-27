<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { useAuth } from './stores/auth'
const auth = useAuth()
const expire = () => { auth.clear(); auth.error = 'Сессия истекла. Войдите снова.' }
onMounted(() => { window.addEventListener('session-expired', expire); void auth.restore() })
onUnmounted(() => window.removeEventListener('session-expired', expire))
</script>
<template>
  <header class="topbar"><RouterLink to="/" class="wordmark"><span class="logo">Aa</span> English / <span>с нуля</span></RouterLink><span v-if="auth.user" class="user">{{ auth.user.name }}</span></header>
  <main class="main">
    <article v-if="auth.busy" class="card" role="status">Загрузка…</article>
    <article v-else-if="!auth.user" class="hero login">
      <span class="eyebrow">АНГЛИЙСКИЙ НА КАЖДЫЙ ДЕНЬ</span><h1>Учить английский<br>маленькими шагами.</h1>
      <p>16 уроков, упражнения и словарь с личными ассоциациями.</p>
      <p v-if="auth.error" class="error" role="alert">{{ auth.error }}</p>
      <button v-if="auth.dev" class="primary" @click="auth.loginDev()">Войти в демо</button>
      <p v-else>Для входа откройте приложение через Telegram-бота.</p>
      <button class="secondary" @click="auth.restore()">Повторить подключение</button>
    </article>
    <RouterView v-else />
  </main>
  <nav v-if="auth.user" aria-label="Основная навигация" class="nav">
    <RouterLink to="/">Главная</RouterLink><RouterLink to="/lessons">Уроки</RouterLink><RouterLink to="/words">Словарь</RouterLink><RouterLink to="/training">Практика</RouterLink><RouterLink to="/progress">Статистика</RouterLink><RouterLink to="/profile">Профиль</RouterLink>
  </nav>
</template>
