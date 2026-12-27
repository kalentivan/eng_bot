<script setup lang="ts">
import { watch, ref, computed, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { client, fetchAudio, unwrap, type Schema } from '../api/client'
const route=useRoute(), words=ref<Schema['Word'][]>([]), selected=ref<Schema['Word']>(), association=ref(''), error=ref(''), status=ref(''), busy=ref(false), loading=ref(true), search=ref(''), mode=ref<'personal'|'all'|'lesson'>('personal'), tts=ref(false), personalIds=ref(new Set<string>())
let player:HTMLAudioElement|undefined,url:string|undefined,abort:AbortController|undefined
const filtered=computed(()=>words.value.filter(w=>(w.english+' '+w.russian).toLowerCase().includes(search.value.toLowerCase())))
async function load(){
  loading.value=true;error.value='';selected.value=undefined
  try{
    const personal=unwrap(await client.GET('/api/v1/words/personal'))
    personalIds.value=new Set(personal.map(w=>w.id))
    words.value=mode.value==='personal'?personal:mode.value==='lesson'&&route.query.lesson?unwrap(await client.GET('/api/v1/lessons/{lesson_id}/words',{params:{path:{lesson_id:String(route.query.lesson)}}})):unwrap(await client.GET('/api/v1/words',{params:{query:{limit:200}}}))
    tts.value=unwrap(await client.GET('/api/v1/config')).tts_enabled
  }catch(e){error.value=String(e)}finally{loading.value=false}
}
watch(()=>route.query.lesson,()=>{mode.value=route.query.lesson?'lesson':'personal';void load()},{immediate:true})
function switchMode(value:'personal'|'all'|'lesson'){mode.value=value;void load()}
async function choose(word:Schema['Word']){
  selected.value=word;association.value='';status.value='';error.value='';busy.value=true
  try {association.value=unwrap(await client.GET('/api/v1/words/{word_id}/association',{params:{path:{word_id:word.id}}}))?.text || ''}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
async function add(){if(!selected.value)return;busy.value=true;try{unwrap(await client.PUT('/api/v1/words/{word_id}/personal',{params:{path:{word_id:selected.value.id}}}));personalIds.value=new Set([...personalIds.value,selected.value.id]);status.value='Слово добавлено в личный словарь'}catch(e){error.value=String(e)}finally{busy.value=false}}
async function save(){
  if(!selected.value)return;busy.value=true;error.value='';status.value=''
  try{unwrap(await client.PUT('/api/v1/words/{word_id}/association',{params:{path:{word_id:selected.value.id}},body:{text:association.value}}));personalIds.value=new Set([...personalIds.value,selected.value.id]);status.value='Ассоциация сохранена в личном словаре'}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
function stopAudio(){abort?.abort();player?.pause();if(url)URL.revokeObjectURL(url);player=undefined;url=undefined}
async function speak(){
  if(!selected.value||!tts.value)return;stopAudio();abort=new AbortController()
  try{const blob=await fetchAudio('/api/v1/speech/words/'+selected.value.id,abort.signal);url=URL.createObjectURL(blob);player=new Audio(url);player.onended=stopAudio;await player.play()}catch(e){error.value=String(e)}
}
function closeWord(){stopAudio();selected.value=undefined;if(mode.value==='personal')void load()}
onUnmounted(stopAudio)
</script>
<template>
  <div class="page-title"><h1>{{mode==='personal'?'Мой словарь':mode==='lesson'?'Словарь урока':'Все слова'}}</h1><p>Связывайте новые слова с личными образами.</p></div>
  <p v-if="error" class="error" role="alert">{{error}}</p>
  <template v-if="selected"><article class="card"><button class="secondary" :disabled="busy" @click="closeWord">← К словарю</button><h2 class="word">{{selected.english}}</h2><p v-if="selected.transcription">{{selected.transcription}}</p><p>{{selected.russian}}</p><p v-if="selected.example" class="example">{{selected.example}}</p>
    <div class="actions"><button type="button" class="secondary" :disabled="!tts" @click="speak">Озвучить</button><button type="button" class="secondary" :disabled="busy||personalIds.has(selected.id)" @click="add">{{personalIds.has(selected.id)?'В личном словаре':'Добавить в словарь'}}</button></div>
    <form @submit.prevent="save"><label>Моя ассоциация<textarea v-model="association" maxlength="2000" rows="4" :disabled="busy" placeholder="Например, образ или история, которая помогает вспомнить слово"></textarea></label><button class="primary" :disabled="busy">Сохранить</button><p class="feedback" role="status">{{status}}</p></form></article></template>
  <template v-else><div class="actions"><button :class="mode==='personal'?'primary':'secondary'" @click="switchMode('personal')">Мой словарь</button><button :class="mode==='all'?'primary':'secondary'" @click="switchMode('all')">Все слова</button><button v-if="route.query.lesson" :class="mode==='lesson'?'primary':'secondary'" @click="switchMode('lesson')">Слова урока</button></div>
    <label>Поиск слов<input v-model="search" placeholder="Введите слово или перевод" /></label><p v-if="loading" role="status">Загрузка…</p><p v-else-if="!filtered.length">{{mode==='personal'&&!search?'Добавьте слова из общего словаря или сохраните ассоциацию.':'Слова не найдены.'}}</p>
    <div v-else class="list"><button v-for="w in filtered" :key="w.id" class="word-row card" @click="choose(w)"><strong>{{w.english}}</strong><span>{{w.russian}}</span><span aria-hidden="true">{{personalIds.has(w.id)?'✓':'→'}}</span></button></div>
  </template>
</template>
