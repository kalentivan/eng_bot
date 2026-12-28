<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import { useAuth } from '../stores/auth'
import LessonList from '../components/LessonList.vue'
const auth=useAuth(), progress=ref<Schema['Progress']>(),lessons=ref<Schema['Lesson'][]>([]),error=ref('')
const next=computed(()=>lessons.value.find(l=>l.published&&!progress.value?.lessons.find(p=>p.lesson_id===l.id)?.completed)||lessons.value.find(l=>l.published))
onMounted(async()=>{try{lessons.value=unwrap(await client.GET('/api/v1/lessons'));progress.value=unwrap(await client.GET('/api/v1/progress'))}catch(e){error.value=String(e)}})
</script>
<template>
  <section class="hero"><span class="eyebrow">ВАШ КУРС</span><h1>Привет, {{auth.user?.name}}!</h1><p>Учите английский маленькими шагами.</p><RouterLink v-if="next" :to="'/lessons/'+next.id" class="primary">Продолжить: {{next.title}}</RouterLink></section>
  <p v-if="error" class="error" role="alert">{{error}}</p>
  <section class="stats"><div class="card"><strong>{{progress?.completed_lessons??'—'}} / 16</strong><span>уроков пройдено</span></div><div class="card"><strong>{{progress?.personal_words??'—'}}</strong><span>личных слов</span></div><div class="card"><strong>{{progress?.attempts??'—'}}</strong><span>заданий выполнено</span></div><div class="card"><strong>{{progress?.accuracy??'—'}}%</strong><span>точность ответов</span></div></section>
  <h2>Все уроки</h2><LessonList :lessons="lessons" :progress="progress"/>
</template>
