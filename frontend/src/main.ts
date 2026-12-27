import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Home from './views/Home.vue'
import Lessons from './views/Lessons.vue'
import Lesson from './views/Lesson.vue'
import Vocabulary from './views/Vocabulary.vue'
import Training from './views/Training.vue'
import Progress from './views/Progress.vue'
import Profile from './views/Profile.vue'
import Subscription from './views/Subscription.vue'
import { initTelegram } from './platform/telegram'
import './style.css'

initTelegram()
const router = createRouter({history: createWebHistory(), routes: [
  { path: '/', component: Home }, { path: '/lessons', component: Lessons },
  { path: '/lessons/:id', component: Lesson }, { path: '/words', component: Vocabulary },
  { path: '/training', component: Training }, { path: '/progress', component: Progress }, { path: '/profile', component: Profile }, { path: '/subscription', component: Subscription },
]})
createApp(App).use(createPinia()).use(router).mount('#app')
