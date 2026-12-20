import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { mount } from '@vue/test-utils'
import { vi } from 'vitest'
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

export type Reponse = { status: number; body: unknown }

/** Simule fetch : une file de reponses par « METHODE chemin ». */
export function simulerFetch(reponses: Record<string, Reponse[]>) {
  const appels: { cle: string; corps?: unknown; entetes: Record<string, string> }[] = []
  const espion = vi.fn(async (url: string | Request, options: RequestInit = {}) => {
    const requete = url instanceof Request ? url : new Request(`http://localhost${url}`, options)
    const chemin = new URL(requete.url).pathname
    const cle = `${requete.method} ${chemin}`
    const texte = requete.method === 'GET' ? '' : await requete.clone().text()
    appels.push({
      cle,
      corps: texte ? JSON.parse(texte) : undefined,
      entetes: Object.fromEntries(requete.headers.entries()),
    })
    const file = reponses[cle] ?? []
    const r = file.length > 1 ? file.shift()! : file[0]
    if (!r) throw new Error(`Appel inattendu : ${cle}`)
    return new Response(r.status === 204 ? null : JSON.stringify(r.body), {
      status: r.status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', espion)
  return appels
}
