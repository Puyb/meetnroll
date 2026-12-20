import { createPinia } from 'pinia'
import Aura from '@primeuix/themes/aura'
import PrimeVue from 'primevue/config'
import { createApp } from 'vue'
import App from './App.vue'
import { lireConfig } from './config'
import { appliquerLangue, i18n, langueCourante } from './i18n'
import { creerRouteur } from './router'
import { brancherLangueCompte } from './stores/auth'
import './style.css'

lireConfig()
appliquerLangue(langueCourante())

const app = createApp(App).use(createPinia()).use(i18n)
brancherLangueCompte()
app
  .use(creerRouteur())
  // Aura sans personnalisation (Q31). Le site n'a pas de mode sombre : sans `darkModeSelector`,
  // PrimeVue suivrait celui du systeme et afficherait ses composants sur fond noir.
  .use(PrimeVue, { theme: { preset: Aura, options: { darkModeSelector: false } } })
  .mount('#app')
