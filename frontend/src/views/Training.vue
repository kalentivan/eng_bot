<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import ExerciseCard from '../components/ExerciseCard.vue'
const phrases=ref<Schema['ExerciseView'][]>([]), session=ref<string>(), error=ref(''), loading=ref(true)
onMounted(async()=>{try{phrases.value=unwrap(await client.GET('/api/v1/training/phrases'));session.value=unwrap(await client.POST('/api/v1/training/sessions')).id}catch(e){error.value=String(e)}finally{loading.value=false}})
</script>
<template><div class="page-title"><h1>Практика фраз</h1><p>Переведите выражения на английский.</p></div>
<p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p><p v-else-if="!phrases.length">Фразы появятся позже.</p>
<ExerciseCard v-for="phrase in phrases" :key="phrase.id" :exercise="phrase" :session-id="session"/>
</template>
