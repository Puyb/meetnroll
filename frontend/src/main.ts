import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createApp } from 'vue'
import App from './App.vue'
import { lireConfig } from './config'
import { appliquerLangue, i18n, langueCourante } from './i18n'
import { creerRouteur } from './router'
import { brancherLangueCompte } from './stores/auth'
import { ThemeMeetAndRoll } from './theme'
import './style.css'

lireConfig()
appliquerLangue(langueCourante())

const app = createApp(App).use(createPinia()).use(i18n)
brancherLangueCompte()
app
  .use(creerRouteur())
  .use(PrimeVue, { theme: { preset: ThemeMeetAndRoll } })
  .mount('#app')
