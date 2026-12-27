<script setup lang="ts">
import { ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
const props = defineProps<{exercise:Schema['ExerciseView'], sessionId?:string}>()
const answer=ref(''), result=ref<Schema['AttemptView']>(), error=ref(''), busy=ref(false)
let requestId = '', submittedAnswer = ''
async function submit() {
  if (!answer.value.trim() || busy.value) return
  if (submittedAnswer !== answer.value || !requestId) {
    requestId=crypto.randomUUID(); submittedAnswer=answer.value
  }
  busy.value=true; error.value=''
  try {result.value=unwrap(await client.POST('/api/v1/exercises/{exercise_id}/attempts',{
    params:{path:{exercise_id:props.exercise.id}},
    body:{answer:answer.value,request_id:requestId,session_id:props.sessionId}
  }))}
  catch(e){error.value=String(e)}
  finally{busy.value=false}
}
function retry(){answer.value=''; result.value=undefined; error.value='';requestId=''}
</script>
<template>
  <form class="card exercise" @submit.prevent="submit">
    <h3>{{exercise.prompt}}</h3>
    <div v-if="exercise.options.length" class="answers">
      <label v-for="opt in exercise.options" :key="opt" class="option" :class="{selected:answer===opt}"><input type="radio" v-model="answer" :value="opt" :name="exercise.id" :disabled="busy || !!result" /> {{opt}}</label>
    </div>
    <label v-else>Ваш ответ<input v-model="answer" :disabled="busy || !!result" placeholder="Напишите по-английски" maxlength="2000" /></label>
    <p v-if="error" class="error" role="alert">{{error}}</p>
    <div v-if="result" role="status" :class="result.correct?'feedback good':'feedback wrong'"><strong>{{result.correct?'Верно!':'Пока неверно'}}</strong><p>{{result.explanation}}</p></div>
    <button v-if="result" type="button" class="secondary" @click="retry">Попробовать ещё раз</button>
    <button v-else class="primary" :disabled="busy || !answer.trim()">{{busy?'Проверяем…':'Проверить'}}</button>
  </form>
</template>
