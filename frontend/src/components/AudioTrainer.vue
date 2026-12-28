<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { client, fetchAudio, unwrap, type Schema } from '../api/client'
const props=defineProps<{phrases:Schema['AudioPhrase'][],enabled:boolean}>()
const direction=ref<'ru_en'|'en_ru'>('ru_en'), index=ref(0), phase=ref('Готово к запуску'), running=ref(false), paused=ref(false), error=ref(''), settings=ref(false)
const current=computed(()=>props.phrases[index.value])
let generation=0, abort:AbortController|undefined, player:HTMLAudioElement|undefined, url:string|undefined, session:string|undefined, eventId=''
let timer:ReturnType<typeof setTimeout>|undefined, cancelWait:(()=>void)|undefined
function cancel(){
  generation++;abort?.abort();abort=undefined
  if(timer!==undefined){clearTimeout(timer);timer=undefined}
  cancelWait?.();cancelWait=undefined
  if(player){player.pause();player.removeAttribute('src');player.load();player=undefined}
  if(url){URL.revokeObjectURL(url);url=undefined}
  running.value=false
}
function stop(){cancel();paused.value=false;session=undefined;eventId='';index.value=0;phase.value='Остановлено'}
function pause(){cancel();paused.value=true;phase.value='Пауза. Продолжение начнёт текущую фразу заново.'}
async function play(id:string, lang:'ru'|'en', gen:number){
  const blob=await fetchAudio('/api/v1/speech/phrases/'+id+'?language='+lang,abort?.signal)
  if(gen!==generation)throw new Error('Остановлено')
  url=URL.createObjectURL(blob);player=new Audio(url)
  const audio=player
  try{
    await new Promise<void>((resolve,reject)=>{
      cancelWait=()=>reject(new Error('Остановлено'))
      audio.onended=()=>resolve()
      audio.onerror=()=>reject(new Error('Не удалось воспроизвести'))
      void audio.play().catch(reject)
    })
  }finally{if(gen===generation){cancelWait=undefined;player=undefined;if(url)URL.revokeObjectURL(url);url=undefined}}
}
function wait(gen:number){return new Promise<void>((resolve,reject)=>{cancelWait=()=>reject(new Error('Остановлено'));timer=setTimeout(()=>{timer=undefined;cancelWait=undefined;gen===generation?resolve():reject(new Error('Остановлено'))},4000)})}
async function start(){
  if(!props.enabled||!current.value||running.value)return
  cancel();paused.value=false;running.value=true;error.value='';abort=new AbortController();const gen=generation
  try{
    if(!session){const created=unwrap(await client.POST('/api/v1/training/sessions',{body:{mode:'audio'},signal:abort.signal}));if(gen!==generation)return;session=created.id}
    while(gen===generation&&current.value){
      const phrase=current.value
      if(!eventId)eventId=crypto.randomUUID()
      const a=direction.value==='ru_en'?'ru':'en',b=a==='ru'?'en':'ru'
      phase.value='Задание';await play(phrase.exercise_id,a,gen)
      if(gen!==generation)return;phase.value='Пауза — 4 секунды';await wait(gen)
      if(gen!==generation)return;phase.value='Правильный ответ';await play(phrase.exercise_id,b,gen)
      if(gen!==generation)return
      unwrap(await client.POST('/api/v1/training/sessions/{session_id}/listens',{params:{path:{session_id:session}},body:{exercise_id:phrase.exercise_id,request_id:eventId,direction:direction.value},signal:abort.signal}))
      if(gen!==generation)return
      eventId='';index.value++
    }
    if(gen===generation){phase.value='Тренировка завершена';running.value=false;session=undefined}
  }catch(e){if(gen===generation){error.value=String(e);running.value=false;paused.value=true;phase.value='Озвучка прервана'}}
}
function repeat(){const active=running.value||paused.value;cancel();eventId='';if(active)void start()}
function next(){const active=running.value||paused.value;cancel();eventId='';index.value=Math.min(index.value+1,props.phrases.length);if(current.value&&active)void start();else phase.value='Тренировка завершена'}
watch(direction,stop);watch(()=>props.phrases,stop)
onUnmounted(stop)
</script>
<template>
  <article class="card audio-trainer">
    <h2>Аудиотренажёр</h2><p>Послушайте задание, подумайте 4 секунды и услышите правильный ответ. Прослушивание не оценивается как верный ответ.</p>
    <label>Направление<select v-model="direction" :disabled="running"><option value="ru_en">Русский → английский</option><option value="en_ru">Английский → русский</option></select></label>
    <p v-if="!enabled">Озвучка пока недоступна. Письменные упражнения работают.</p>
    <p v-else-if="!phrases.length">Фразы появятся после наполнения урока.</p>
    <template v-else>
      <div class="audio-status"><strong>{{Math.min(index+1,phrases.length)}} / {{phrases.length}}</strong><span role="status">{{phase}}</span></div>
      <h3 v-if="current">{{phase==='Правильный ответ'?(direction==='ru_en'?current.english:current.russian):(direction==='ru_en'?current.russian:current.english)}}</h3>
      <div class="actions"><button v-if="running" type="button" class="secondary" @click="pause">Пауза</button><button v-else type="button" class="primary" @click="index>=phrases.length?(index=0,start()):start()">{{paused?'Продолжить':'Запустить'}}</button><button type="button" class="secondary" @click="stop">Стоп</button><button :disabled="!current" type="button" class="secondary" @click="repeat">Повторить</button><button :disabled="!current" type="button" class="secondary" @click="next">Дальше</button></div>
      <p v-if="error" class="error" role="alert">{{error}}. Попробуйте продолжить.</p>
    </template>
    <button class="secondary" type="button" @click="settings=!settings">Настройки</button><p v-if="settings">Пауза 4 секунды. Дополнительные настройки появятся позже.</p>
  </article>
</template>
