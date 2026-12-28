<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import LessonList from '../components/LessonList.vue'
const items=ref<Schema['Lesson'][]>([]),progress=ref<Schema['Progress']>(),error=ref(''),loading=ref(true)
onMounted(async()=>{try{items.value=unwrap(await client.GET('/api/v1/lessons'));progress.value=unwrap(await client.GET('/api/v1/progress'))}catch(e){error.value=String(e)}finally{loading.value=false}})
</script>
<template><div class="page-title"><h1>Уроки</h1><p>16 шагов к уверенной речи</p></div><p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p><LessonList v-else :lessons="items" :progress="progress"/></template>
