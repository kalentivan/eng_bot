<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { client, unwrap, type Schema } from '../api/client'
import ExerciseCard from '../components/ExerciseCard.vue'
import AudioTrainer from '../components/AudioTrainer.vue'
const phrases=ref<Schema['ExerciseView'][]>([]), audio=ref<Schema['AudioPhrase'][]>([]), session=ref<string>(), error=ref(''), loading=ref(true), tts=ref(false), mode=ref('written'), index=ref(0), resolved=ref(false), direction=ref<'ru_en'|'en_ru'>('ru_en')
onMounted(async()=>{try{phrases.value=unwrap(await client.GET('/api/v1/training/phrases'));audio.value=unwrap(await client.GET('/api/v1/training/audio'));tts.value=unwrap(await client.GET('/api/v1/config')).tts_enabled;session.value=unwrap(await client.POST('/api/v1/training/sessions',{body:{mode:'written'}})).id}catch(e){error.value=String(e)}finally{loading.value=false}})
</script>
<template><div class="page-title"><h1>Практика фраз</h1><p>Письменный и аудиотренажёр</p></div>
<p v-if="loading" role="status">Загрузка…</p><p v-else-if="error" class="error" role="alert">{{error}}</p>
<template v-else><div class="actions"><button :class="mode==='written'?'primary':'secondary'" @click="mode='written'">Письменно</button><button :class="mode==='audio'?'primary':'secondary'" @click="mode='audio'">Аудио</button></div><AudioTrainer v-if="mode==='audio'" :phrases="audio" :enabled="tts"/>
<template v-else><label>Направление<select v-model="direction" @change="index=0;resolved=false"><option value="ru_en">Русский → английский</option><option value="en_ru">Английский → русский</option></select></label><p v-if="!phrases.length">Фразы появятся позже.</p><template v-else-if="phrases[index]"><p>{{index+1}} / {{phrases.length}}</p><ExerciseCard :key="phrases[index]!.id+direction" :exercise="phrases[index]!" :session-id="session" :direction="direction" @completed="resolved=true"/><button v-if="resolved" class="primary" @click="index++;resolved=false">Следующее задание</button></template><button v-else class="secondary" @click="index=0;resolved=false">Начать снова</button></template></template>
</template>
