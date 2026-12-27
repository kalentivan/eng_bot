<script setup lang="ts">
import { nextTick, onUnmounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
const props = defineProps<{exercise:Schema['ExerciseView'], sessionId?:string, direction?:'ru_en'|'en_ru'}>()
const emit=defineEmits<{completed:[value:Schema['AttemptView']]}>()
const answer=ref(''), result=ref<Schema['AttemptView']>(), error=ref(''), busy=ref(false)
const ticket=ref<Schema['TicketView']>(), seconds=ref(0), field=ref<HTMLInputElement>()
let issueId='', endAt=0, timer:ReturnType<typeof setInterval>|undefined, pending:string|null=null
function clearTimer(){if(timer!==undefined){clearInterval(timer);timer=undefined}}
function tick(){seconds.value=Math.max(0,Math.ceil((endAt-performance.now())/1000));if(seconds.value===0){clearTimer();void submit(true)}}
async function start(){
  if(busy.value)return
  busy.value=true;error.value=''
  if(!issueId)issueId=crypto.randomUUID()
  try{
    const response=unwrap(await client.POST('/api/v1/exercises/{exercise_id}/ticket',{params:{path:{exercise_id:props.exercise.id}},body:{request_id:issueId,session_id:props.sessionId,direction:props.direction??'ru_en'}}))
    if(response.remaining_ms<=0){issueId='';error.value='Время закончилось до получения задания. Начните заново.';return}
    ticket.value=response;endAt=performance.now()+response.remaining_ms;seconds.value=Math.ceil(response.remaining_ms/1000)
    await nextTick();field.value?.focus();timer=setInterval(tick,100)
  }catch(e){error.value=String(e)}finally{busy.value=false}
}
async function submit(timeout=false){
  if(!ticket.value||busy.value||result.value||(!timeout&&pending===null&&!answer.value.trim()))return
  clearTimer()
  if(pending===null)pending=answer.value
  busy.value=true;error.value=''
  try{
    result.value=unwrap(await client.POST('/api/v1/exercises/{exercise_id}/attempts',{params:{path:{exercise_id:props.exercise.id}},body:{answer:pending,request_id:ticket.value.id,session_id:props.sessionId}}))
    emit('completed',result.value)
  }catch(e){error.value=String(e)+' — повторите отправку, ответ сохранится только один раз.'}
  finally{busy.value=false}
}
function retry(){clearTimer();answer.value='';result.value=undefined;error.value='';ticket.value=undefined;issueId='';pending=null;seconds.value=0}
onUnmounted(clearTimer)
</script>
<template>
  <form class="card exercise" @submit.prevent="submit()">
    <div class="exercise-head"><h3>{{ticket?.prompt??'Письменное задание'}}</h3><span v-if="ticket&&!result" class="timer" :class="{urgent:seconds<=2}" role="status" aria-label="Осталось секунд">{{seconds}} с</span></div>
    <template v-if="ticket">
      <div v-if="ticket.options.length" class="answers"><label v-for="opt in ticket.options" :key="opt" class="option" :class="{selected:answer===opt}"><input type="radio" v-model="answer" :value="opt" :name="exercise.id" :disabled="busy || !!result || pending!==null" />{{opt}}</label></div>
      <label v-else>Ваш ответ<input ref="field" v-model="answer" :disabled="busy||!!result||pending!==null" placeholder="Напишите перевод" maxlength="2000" autocomplete="off" /></label>
      <div v-if="result" role="status" :class="result.correct?'feedback good':'feedback wrong'"><strong>{{result.status==='timeout'?'Время истекло':result.correct?'Верно!':'Пока неверно'}}</strong><p>Правильный вариант: {{result.correct_answer}}</p><p>{{result.explanation}}</p></div>
      <button v-if="result" type="button" class="secondary" @click="retry">Повторить задание</button>
      <button v-else class="primary" :disabled="busy || (!answer.trim()&&pending===null)">{{busy?'Проверяем…':pending!==null?'Повторить отправку':'Проверить'}}</button>
    </template>
    <template v-else><p>Таймер начнётся после получения задания. По умолчанию 5 секунд.</p><button type="button" class="primary" :disabled="busy" @click="start">{{busy?'Получаем…':'Начать задание'}}</button></template>
    <p v-if="error" class="error" role="alert">{{error}}</p>
  </form>
</template>
