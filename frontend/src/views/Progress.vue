<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
const progress=ref<Schema['Progress']>(), lessons=ref<Schema['Lesson'][]>([]), error=ref('')
onMounted(async()=>{try {progress.value=unwrap(await client.GET('/api/v1/progress'));lessons.value=unwrap(await client.GET('/api/v1/lessons'))}catch(e){error.value=String(e)}})
</script>
<template><div class="page-title"><h1>Ваш прогресс</h1><p>Каждый ответ — ещё один шаг вперёд.</p></div>
<p v-if="error" class="error" role="alert">{{error}}</p><p v-else-if="!progress" role="status">Загрузка…</p>
<template v-else><section class="stats"><div class="card"><strong>{{progress.completed_lessons}} / 16</strong><span>пройдено</span></div><div class="card"><strong>{{progress.correct_attempts}} / {{progress.attempts}}</strong><span>верных ответов</span></div><div class="card"><strong>{{progress.accuracy}}%</strong><span>точность без тайм-аутов</span></div><div class="card"><strong>{{progress.incorrect_attempts}}</strong><span>ошибок</span></div><div class="card"><strong>{{progress.timeout_attempts}}</strong><span>тайм-аутов</span></div><div class="card"><strong>{{progress.audio_listens}}</strong><span>прослушанных фраз</span></div><div class="card"><strong>{{progress.personal_words}}</strong><span>слов в личном словаре</span></div></section>
<article class="card" v-for="l in progress.lessons.filter(l=>l.total)" :key="l.lesson_id"><h3>{{lessons.find(x=>x.id===l.lesson_id)?.title}}</h3><progress :max="l.total" :value="l.correct">{{l.correct}}/{{l.total}}</progress><p>{{l.correct}} из {{l.total}} заданий решено</p></article></template></template>
