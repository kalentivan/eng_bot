<script setup lang="ts">
import { watch, ref, computed, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { client, fetchAudio, fetchImage, transcribeAudio, unwrap, type Schema } from '../api/client'
const route=useRoute(), words=ref<(Schema['Word']&Partial<Schema['PersonalWordView']>)[]>([]), selected=ref<Schema['Word']>(), association=ref(''), error=ref(''), status=ref(''), busy=ref(false), loading=ref(true), search=ref(''), mode=ref<'personal'|'all'|'lesson'>('personal'), tts=ref(false), personalIds=ref(new Set<string>())
const ai=ref(false),demo=ref(false),stt=ref(false),imageUrl=ref(''),imageDescription=ref(''),history=ref<Schema['GenerationView'][]>([]),recording=ref(false)
let imageAbort:AbortController|undefined, mic:MediaRecorder|undefined, stream:MediaStream|undefined, recordTimer:ReturnType<typeof setTimeout>|undefined, sttAbort:AbortController|undefined, acceptRecording=false
let player:HTMLAudioElement|undefined,url:string|undefined,abort:AbortController|undefined
const filtered=computed(()=>words.value.filter(w=>(w.english+' '+w.russian).toLowerCase().includes(search.value.toLowerCase())))
async function load(){
  loading.value=true;error.value='';selected.value=undefined
  try{
    const personal=unwrap(await client.GET('/api/v1/words/personal'))
    personalIds.value=new Set(personal.map(w=>w.id))
    words.value=mode.value==='personal'?personal:mode.value==='lesson'&&route.query.lesson?unwrap(await client.GET('/api/v1/lessons/{lesson_id}/words',{params:{path:{lesson_id:String(route.query.lesson)}}})):unwrap(await client.GET('/api/v1/words',{params:{query:{limit:200}}}))
    const config=unwrap(await client.GET('/api/v1/config'));tts.value=config.tts_enabled;ai.value=config.ai_enabled;demo.value=config.ai_demo;stt.value=config.stt_enabled
  }catch(e){error.value=String(e)}finally{loading.value=false}
}
watch(()=>route.query.lesson,()=>{mode.value=route.query.lesson?'lesson':'personal';void load()},{immediate:true})
function switchMode(value:'personal'|'all'|'lesson'){mode.value=value;void load()}
async function choose(word:Schema['Word']){
  selected.value=word;association.value='';status.value='';error.value='';busy.value=true
  clearImage();history.value=[]
  try {await reloadAssociation(word.id);if(ai.value)history.value=unwrap(await client.GET('/api/v1/words/{word_id}/association/suggestions',{params:{path:{word_id:word.id}}}))}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
async function add(){if(!selected.value)return;busy.value=true;try{unwrap(await client.PUT('/api/v1/words/{word_id}/personal',{params:{path:{word_id:selected.value.id}}}));personalIds.value=new Set([...personalIds.value,selected.value.id]);status.value='Слово добавлено в личный словарь'}catch(e){error.value=String(e)}finally{busy.value=false}}
async function save(){
  if(!selected.value)return;busy.value=true;error.value='';status.value=''
  try{unwrap(await client.PUT('/api/v1/words/{word_id}/association',{params:{path:{word_id:selected.value.id}},body:{text:association.value}}));personalIds.value=new Set([...personalIds.value,selected.value.id]);status.value='Ассоциация сохранена в личном словаре'}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
function clearImage(){imageAbort?.abort();if(imageUrl.value)URL.revokeObjectURL(imageUrl.value);imageUrl.value='';imageDescription.value=''}
async function reloadAssociation(id:string){
  const saved=unwrap(await client.GET('/api/v1/words/{word_id}/association',{params:{path:{word_id:id}}}))
  association.value=saved?.text??'';clearImage();imageDescription.value=saved?.image_description??''
  if(saved?.image_id){imageAbort=new AbortController();const blob=await fetchImage(saved.image_id,imageAbort.signal);if(selected.value?.id===id)imageUrl.value=URL.createObjectURL(blob)}
}
async function suggest(){
  if(!selected.value||!ai.value)return;busy.value=true;error.value=''
  const word_id=selected.value.id
  try{const item=unwrap(await client.POST('/api/v1/words/{word_id}/association/suggestions',{params:{path:{word_id}},body:{request_id:crypto.randomUUID()}}));association.value=item.text??'';history.value=[item,...history.value];status.value='Предложение можно изменить перед сохранением'}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
async function generate(){
  if(!selected.value||!ai.value)return;busy.value=true;error.value=''
  const word_id=selected.value.id
  try{unwrap(await client.POST('/api/v1/words/{word_id}/association/image',{params:{path:{word_id}},body:{request_id:crypto.randomUUID(),description:association.value,regenerate:!!imageUrl.value&&imageDescription.value===association.value}}));await reloadAssociation(word_id);personalIds.value=new Set([...personalIds.value,word_id]);status.value='Ассоциация и иллюстрация сохранены'}
  catch(e){error.value=String(e)}finally{busy.value=false}
}
function endRecording(process:boolean){
  acceptRecording=process;if(recordTimer!==undefined){clearTimeout(recordTimer);recordTimer=undefined}
  if(mic?.state==='recording')mic.stop()
  stream?.getTracks().forEach(t=>t.stop());stream=undefined;recording.value=false
}
async function dictate(){
  if(recording.value){endRecording(true);return}
  if(!stt.value||!selected.value)return
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){error.value='Микрофон недоступен. Используйте ручной ввод.';return}
  const wordId=selected.value.id
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true});if(selected.value?.id!==wordId){stream.getTracks().forEach(t=>t.stop());return}
    const preferred=['audio/webm','audio/mp4','audio/ogg'].find(type=>MediaRecorder.isTypeSupported(type))
    mic=new MediaRecorder(stream,preferred?{mimeType:preferred}:undefined);const recorder=mic,chunks:Blob[]=[]
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
    recorder.onstop=async()=>{if(!acceptRecording||selected.value?.id!==wordId)return;busy.value=true;sttAbort=new AbortController()
      try{const blob=new Blob(chunks,{type:recorder.mimeType||'audio/webm'});const text=await transcribeAudio(blob,sttAbort.signal);if(selected.value?.id===wordId){association.value=text;status.value='Текст распознан. Проверьте и сохраните вручную.'}}
      catch(e){error.value=String(e)+' — ручной ввод остаётся доступен.'}finally{busy.value=false}}
    acceptRecording=true;recorder.start();recording.value=true;recordTimer=setTimeout(()=>endRecording(true),10000)
  }catch(e){endRecording(false);error.value='Микрофон недоступен. Используйте ручной ввод.'}
}
function stopAudio(){abort?.abort();player?.pause();if(url)URL.revokeObjectURL(url);player=undefined;url=undefined}
async function speak(){
  if(!selected.value||!tts.value)return;stopAudio();abort=new AbortController()
  try{const blob=await fetchAudio('/api/v1/speech/words/'+selected.value.id,abort.signal);url=URL.createObjectURL(blob);player=new Audio(url);player.onended=stopAudio;await player.play()}catch(e){error.value=String(e)}
}
function closeWord(){stopAudio();clearImage();endRecording(false);sttAbort?.abort();selected.value=undefined;if(mode.value==='personal')void load()}
onUnmounted(()=>{stopAudio();clearImage();endRecording(false);sttAbort?.abort()})
</script>
<template>
  <div class="page-title"><h1>{{mode==='personal'?'Мой словарь':mode==='lesson'?'Словарь урока':'Все слова'}}</h1><p>Связывайте новые слова с личными образами.</p></div>
  <p v-if="error" class="error" role="alert">{{error}}</p>
  <template v-if="selected"><article class="card"><button class="secondary" :disabled="busy" @click="closeWord">← К словарю</button><h2 class="word">{{selected.english}}</h2><p v-if="selected.transcription">{{selected.transcription}}</p><p>{{selected.russian}}</p><p v-if="selected.example" class="example">{{selected.example}}</p>
    <div class="actions"><button type="button" class="secondary" :disabled="!tts" @click="speak">Озвучить</button><button type="button" class="secondary" :disabled="busy||personalIds.has(selected.id)" @click="add">{{personalIds.has(selected.id)?'В личном словаре':'Добавить в словарь'}}</button></div>
    <form @submit.prevent="save"><label>Моя ассоциация<textarea v-model="association" maxlength="2000" rows="4" :disabled="busy" placeholder="Например, образ или история, которая помогает вспомнить слово"></textarea></label><div class="actions"><button type="button" class="secondary" :disabled="busy||!ai||recording" @click="suggest">Предложить ассоциацию</button><button type="button" class="secondary" :disabled="busy||!stt" @click="dictate">{{recording?'Остановить запись':'Микрофон'}}</button></div><p v-if="demo" class="tag">Демо-генератор без внешнего ИИ</p><p v-if="!stt" class="tag">Диктовка отключена без настроенного STT</p><button class="primary" :disabled="busy||recording">Сохранить</button><button type="button" class="secondary" :disabled="busy||!ai||recording" @click="generate">{{imageUrl?'Сгенерировать новую картинку':'Сгенерировать картинку'}}</button><p class="feedback" role="status">{{status}}</p></form><img v-if="imageUrl" :src="imageUrl" alt="Личная иллюстрация к ассоциации" class="association-image"/><p v-if="imageUrl&&imageDescription!==association" class="feedback">Картинка относится к прежнему описанию. Можно создать новую.</p><details v-if="history.length"><summary>История предложений</summary><button v-for="item in history" :key="item.id" class="secondary" type="button" :disabled="busy" @click="association=item.text??''">{{item.text}}</button></details></article></template>
  <template v-else><div class="actions"><button :class="mode==='personal'?'primary':'secondary'" @click="switchMode('personal')">Мой словарь</button><button :class="mode==='all'?'primary':'secondary'" @click="switchMode('all')">Все слова</button><button v-if="route.query.lesson" :class="mode==='lesson'?'primary':'secondary'" @click="switchMode('lesson')">Слова урока</button></div>
    <label>Поиск слов<input v-model="search" placeholder="Введите слово или перевод" /></label><p v-if="loading" role="status">Загрузка…</p><p v-else-if="!filtered.length">{{mode==='personal'&&!search?'Добавьте слова из общего словаря или сохраните ассоциацию.':'Слова не найдены.'}}</p>
    <div v-else class="list"><button v-for="w in filtered" :key="w.id" class="word-row card" @click="choose(w)"><strong>{{w.english}}</strong><span>{{w.russian}}</span><span aria-hidden="true">{{personalIds.has(w.id)?'✓':'→'}}</span><small v-if="w.association_text" class="word-association">{{w.association_text}} <span v-if="w.image_id"> · есть иллюстрация</span></small></button></div>
  </template>
</template>
