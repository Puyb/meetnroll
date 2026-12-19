import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { i18n } from '@/i18n'
import { routes } from '@/router'

export async function monterApp(chemin = '/') {
  const routeur = createRouter({ history: createMemoryHistory(), routes })
  await routeur.push(chemin)
  await routeur.isReady()
  const wrapper = mount(App, { global: { plugins: [createPinia(), i18n, routeur, PrimeVue] } })
  await new Promise((resolve) => setTimeout(resolve, 0))
  return { wrapper, routeur }
}
