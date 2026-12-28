<script setup lang="ts">
import { useAuth } from '../stores/auth'
import { useBilling } from '../stores/billing'
const auth=useAuth(), billing=useBilling()
</script>
<template><div class="page-title"><h1>Профиль</h1></div><article class="card"><h2>{{auth.user?.name}}</h2><p>Ваш словарь и прогресс сохраняются в аккаунте.</p><RouterLink v-if="billing.status?.can_purchase" class="primary" to="/subscription">Управление подпиской</RouterLink><button class="secondary" @click="auth.clear()">Выйти</button></article></template>
