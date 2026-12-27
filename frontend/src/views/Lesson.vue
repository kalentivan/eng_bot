<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { useRoute } from 'vue-router'
import { client, unwrap, type Schema } from '../api/client'
import ExerciseCard from '../components/ExerciseCard.vue'
import AudioTrainer from '../components/AudioTrainer.vue'
const route=useRoute(), lesson=ref<Schema['Lesson']>(), exercises=ref<Schema['ExerciseView'][]>([]), phrases=ref<Schema['AudioPhrase'][]>([]), words=ref<Schema['Word'][]>([]), progress=ref<Schema['LessonProgress']>(), error=ref(''), loading=ref(true), tts=ref(false), index=ref(0), resolved=ref(false), section=ref('theory')
type Block={type:string,title:string,text?:string,columns?:string[],rows?:string[][]}
const blocks=computed(()=>((lesson.value?.blocks??[]) as Block[]).filter(b=>!['quiz','vocabulary','voice-training'].includes(b.type)))
async function updateProgress(){const data=unwrap(await client.GET('/api/v1/progress'));progress.value=data.lessons.find(p=>p.lesson_id===lesson.value?.id)}
watch(()=>route.params.id,async id=>{loading.value=true;error.value='';index.value=0;resolved.value=false;section.value='theory';try{
  const path={lesson_id:String(id)};lesson.value=unwrap(await client.GET('/api/v1/lessons/{lesson_id}',{params:{path}}))
  const [e,w,a,c]=await Promise.all([client.GET('/api/v1/lessons/{lesson_id}/exercises',{params:{path}}),client.GET('/api/v1/lessons/{lesson_id}/words',{params:{path}}),client.GET('/api/v1/training/audio',{params:{query:{lesson_id:path.lesson_id}}}),client.GET('/api/v1/config')])
  exercises.value=unwrap(e);words.value=unwrap(w);phrases.value=unwrap(a);tts.value=unwrap(c).tts_enabled;await updateProgress()
}catch(e){error.value=String(e)}finally{loading.value=false}},{immediate:true})
async function completed(){resolved.value=true;try{await updateProgress()}catch(e){error.value=String(e)}}
</script>
<template>
  <RouterLink to="/lessons" class="back">← Все уроки</RouterLink>
  <p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p>
  <template v-else-if="lesson">
    <div class="page-title"><span class="eyebrow">УРОК {{lesson.position}}</span><h1>{{lesson.title}}</h1><p>{{lesson.summary}}</p><progress :value="progress?.percentage??0" max="100"></progress><p>{{progress?.percentage??0}}% выполнения</p></div>
    <div class="tabs"><button v-for="[key,label] in [['theory','Конспект'],['video','Видео'],['words','Словарь'],['written','Письменно'],['audio','Аудио'],['results','Результаты']]" :key="key" type="button" :class="section===key?'primary':'secondary'" @click="section=key!">{{label}}</button></div>
    <p v-if="!lesson.published" class="feedback">Этот урок ещё готовится; доступен план.</p>
    <template v-if="section==='theory'"><article class="card" v-for="(block,i) in blocks" :key="i"><h2>{{block.title}}</h2>
      <div v-if="block.type==='table'" class="table-wrap"><table><thead><tr><th v-for="col in block.columns" :key="col">{{col}}</th></tr></thead><tbody><tr v-for="(row,r) in block.rows" :key="r"><td v-for="(cell,c) in row" :key="c">{{cell}}</td></tr></tbody></table></div><p v-else :class="{diagram:block.type==='diagram'}">{{block.text}}</p></article><p v-if="!blocks.length">Конспект пока не готов.</p></template>
    <article v-if="section==='video'" class="card"><h2>Видео</h2><a v-if="lesson.video_url" :href="lesson.video_url" target="_blank" rel="noopener noreferrer" class="primary">Открыть разрешённый источник</a><p v-else>Видео пока недоступно.</p></article>
    <article v-if="section==='words'" class="card"><h2>Словарь урока</h2><p v-if="!words.length">Слова пока не добавлены.</p><div v-for="w in words" :key="w.id" class="word-row"><strong>{{w.english}}</strong><span>{{w.russian}}</span></div><RouterLink v-if="words.length" :to="{path:'/words',query:{lesson:lesson.id}}" class="primary">Открыть карточки слов</RouterLink></article>
    <template v-if="section==='written'"><p v-if="!exercises.length">Упражнения пока недоступны.</p><template v-else-if="exercises[index]"><p>Задание {{index+1}} из {{exercises.length}}</p><ExerciseCard :key="exercises[index]!.id" :exercise="exercises[index]!" @completed="completed"/><button v-if="resolved" class="primary" @click="index++;resolved=false">Следующее задание</button></template><article v-else class="card"><h2>Тренировка завершена</h2><button class="secondary" @click="index=0;resolved=false">Начать снова</button></article></template>
    <AudioTrainer v-if="section==='audio'" :phrases="phrases" :enabled="tts"/>
    <article v-if="section==='results'" class="card"><h2>Результаты урока</h2><strong>{{progress?.percentage??0}}%</strong><p>Решено {{progress?.correct??0}} из {{progress?.total??0}} обязательных заданий</p></article>
  </template>
</template>
