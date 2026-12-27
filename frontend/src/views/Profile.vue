<script setup lang="ts">
import { useAuth } from '../stores/auth'
const auth=useAuth()
</script>
<template><div class="page-title"><h1>Профиль</h1></div><article class="card"><h2>{{auth.user?.name}}</h2><p>Ваш словарь и прогресс сохраняются в аккаунте.</p><button class="secondary" @click="auth.clear()">Выйти</button></article></template>
