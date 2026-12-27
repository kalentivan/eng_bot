<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import { useAuth } from '../stores/auth'
const auth = useAuth()
const progress = ref<Schema['Progress']>()
const lessons = ref<Schema['Lesson'][]>([])
const error = ref('')
const next = computed(() => lessons.value.find(l => l.published && !progress.value?.lessons.find(p => p.lesson_id === l.id)?.completed) || lessons.value.find(l => l.published))
onMounted(async () => { try { lessons.value=unwrap(await client.GET('/api/v1/lessons')); progress.value=unwrap(await client.GET('/api/v1/progress')) } catch(e) {error.value=String(e)} })
</script>
<template>
  <section class="hero">
    <span class="eyebrow">ВАШ КУРС</span><h1>Привет, {{ auth.user?.name }}!</h1>
    <p>Сегодня — хороший день, чтобы сказать что-то по-английски.</p>
    <RouterLink v-if="next" :to="'/lessons/'+next.id" class="primary">Продолжить: {{next.title}}</RouterLink>
  </section>
  <p v-if="error" role="alert" class="error">{{error}}</p>
  <section class="stats"><div class="card"><strong>{{progress?.completed_lessons ?? '—'}} / 16</strong><span>уроков пройдено</span></div><div class="card"><strong>{{progress?.correct_attempts ?? '—'}}</strong><span>верных ответов</span></div></section>
  <h2>Что будем делать?</h2>
  <div class="tiles">
    <RouterLink to="/lessons" class="card tile"><strong>Уроки</strong><span>Грамматика по шагам</span></RouterLink>
    <RouterLink to="/words" class="card tile"><strong>Словарь</strong><span>Запоминайте через ассоциации</span></RouterLink>
    <RouterLink to="/training" class="card tile"><strong>Фразы</strong><span>Проверяйте себя</span></RouterLink>
  </div>
</template>
