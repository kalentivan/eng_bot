<script setup lang="ts">
import type { Schema } from '../api/client'
const props=defineProps<{lessons:Schema['Lesson'][],progress?:Schema['Progress']}>()
const percent=(id:string)=>props.progress?.lessons.find(p=>p.lesson_id===id)?.percentage??0
</script>
<template><div class="list"><RouterLink v-for="l in lessons" :key="l.id" :to="'/lessons/'+l.id" class="card lesson-row" :class="{draft:!l.published}"><span class="number">{{l.position}}</span><div><h3>{{l.title}}</h3><p>{{l.summary}}</p><progress :value="percent(l.id)" max="100"></progress></div><span class="tag">{{l.published?percent(l.id)+'%':'План'}}</span></RouterLink></div></template>
