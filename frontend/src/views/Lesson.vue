<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { client, unwrap, type Schema } from '../api/client'
import ExerciseCard from '../components/ExerciseCard.vue'
const route=useRoute(), lesson=ref<Schema['Lesson']>(), exercises=ref<Schema['ExerciseView'][]>([]), error=ref(''), loading=ref(true)
type Block={type:string,title:string,text?:string,columns?:string[],rows?:string[][]}
watch(()=>route.params.id,async id=>{loading.value=true;error.value='';try{
  const path={lesson_id:String(id)}; lesson.value=unwrap(await client.GET('/api/v1/lessons/{lesson_id}',{params:{path}}))
  exercises.value=unwrap(await client.GET('/api/v1/lessons/{lesson_id}/exercises',{params:{path}}))
}catch(e){error.value=String(e)}finally{loading.value=false}},{immediate:true})
const blocks=()=>lesson.value?.blocks as Block[] || []
</script>
<template>
  <RouterLink to="/lessons" class="back">← Все уроки</RouterLink>
  <p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p>
  <template v-else-if="lesson">
    <div class="page-title"><span class="eyebrow">УРОК {{lesson.position}}</span><h1>{{lesson.title}}</h1><p>{{lesson.summary}}</p></div>
    <article class="card" v-for="(block,i) in blocks()" :key="i"><h2>{{block.title}}</h2>
      <div v-if="block.type==='table'" class="table-wrap"><table><thead><tr><th v-for="col in block.columns" :key="col">{{col}}</th></tr></thead><tbody><tr v-for="(row,r) in block.rows" :key="r"><td v-for="(cell,c) in row" :key="c">{{cell}}</td></tr></tbody></table></div>
      <p v-else :class="{diagram:block.type==='diagram'}">{{block.text}}</p>
    </article>
    <template v-if="lesson.published"><h2>Упражнения</h2><ExerciseCard v-for="e in exercises" :key="e.id" :exercise="e"/></template>
    <p v-else>Этот урок ещё готовится.</p>
  </template>
</template>
