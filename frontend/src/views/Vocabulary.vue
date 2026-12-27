<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
const words=ref<Schema['Word'][]>([]), selected=ref<Schema['Word']>(), association=ref(''), error=ref(''), status=ref(''), busy=ref(false), loading=ref(true), search=ref('')
const filtered=computed(()=>words.value.filter(w=>(w.english+' '+w.russian).toLowerCase().includes(search.value.toLowerCase())))
onMounted(async()=>{try{words.value=unwrap(await client.GET('/api/v1/words',{params:{query:{limit:200}}}))}catch(e){error.value=String(e)}finally{loading.value=false}})
async function choose(word:Schema['Word']){
  selected.value=word;association.value='';status.value='';error.value='';busy.value=true
  try {association.value=unwrap(await client.GET('/api/v1/words/{word_id}/association',{params:{path:{word_id:word.id}}}))?.text || ''}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
async function save(){
  if(!selected.value)return;busy.value=true;error.value='';status.value=''
  try{unwrap(await client.PUT('/api/v1/words/{word_id}/association',{params:{path:{word_id:selected.value.id}},body:{text:association.value}}));status.value='Ассоциация сохранена'}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
</script>
<template>
  <div class="page-title"><h1>Словарь</h1><p>Связывайте новые слова с личными образами.</p></div>
  <p v-if="error" class="error" role="alert">{{error}}</p>
  <template v-if="selected"><article class="card"><button class="secondary" :disabled="busy" @click="selected=undefined">← К словарю</button><h2 class="word">{{selected.english}}</h2><p>{{selected.russian}}</p><p v-if="selected.example" class="example">{{selected.example}}</p>
    <form @submit.prevent="save"><label>Моя ассоциация<textarea v-model="association" maxlength="2000" rows="4" :disabled="busy" placeholder="Например, образ или история, которая помогает вспомнить слово"></textarea></label><button class="primary" :disabled="busy">Сохранить</button><p class="feedback" role="status">{{status}}</p></form></article></template>
  <template v-else><label>Поиск слов<input v-model="search" placeholder="Введите слово или перевод" /></label><p v-if="loading" role="status">Загрузка…</p><p v-else-if="!filtered.length">Слова не найдены.</p>
    <div v-else class="list"><button v-for="w in filtered" :key="w.id" class="word-row card" @click="choose(w)"><strong>{{w.english}}</strong><span>{{w.russian}}</span><span aria-hidden="true">→</span></button></div>
  </template>
</template>
