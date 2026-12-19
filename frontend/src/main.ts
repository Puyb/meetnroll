import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createApp } from 'vue'
import App from './App.vue'
import { lireConfig } from './config'
import { appliquerLangue, i18n, langueCourante } from './i18n'
import { creerRouteur } from './router'
import { ThemeMeetAndRoll } from './theme'
import './style.css'

lireConfig()
appliquerLangue(langueCourante())

createApp(App)
  .use(createPinia())
  .use(i18n)
  .use(creerRouteur())
  .use(PrimeVue, { theme: { preset: ThemeMeetAndRoll } })
  .mount('#app')
