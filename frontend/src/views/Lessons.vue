<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
const items = ref<Schema['Lesson'][]>([]), error = ref(''), loading = ref(true)
onMounted(async () => { try {items.value=unwrap(await client.GET('/api/v1/lessons'))} catch(e){error.value=String(e)} finally {loading.value=false} })
</script>
<template>
  <div class="page-title"><h1>Уроки</h1><p>16 шагов к уверенной речи</p></div>
  <p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p>
  <div v-else class="list">
    <component v-for="l in items" :key="l.id" :is="l.published?'RouterLink':'article'" :to="l.published?'/lessons/'+l.id:undefined" class="card lesson-row" :class="{draft:!l.published}">
      <span class="number">{{l.position}}</span><div><h3>{{l.title}}</h3><p>{{l.summary}}</p></div><span class="tag">{{l.published?'Открыть':'Скоро'}}</span>
    </component>
  </div>
</template>
