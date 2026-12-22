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

/** Corps JSON, ou multipart : chaque partie texte decodee en JSON si possible, fichiers gardes. */
async function lireCorps(requete: Request): Promise<unknown> {
  if (requete.method === 'GET') return undefined
  if ((requete.headers.get('content-type') ?? '').startsWith('multipart/form-data')) {
    const corps: Record<string, unknown> = {}
    for (const [cle, valeur] of (await requete.clone().formData()).entries()) {
      if (typeof valeur !== 'string') corps[cle] = valeur
      else {
        try {
          corps[cle] = JSON.parse(valeur)
        } catch {
          corps[cle] = valeur
        }
      }
    }
    return corps
  }
  const texte = await requete.clone().text()
  return texte ? JSON.parse(texte) : undefined
}

/** Simule fetch : une file de reponses par « METHODE chemin ». */
export function simulerFetch(reponses: Record<string, Reponse[]>) {
  const appels: {
    cle: string
    query: string
    corps?: unknown
    entetes: Record<string, string>
  }[] = []
  const espion = vi.fn(async (url: string | Request, options: RequestInit = {}) => {
    const requete = url instanceof Request ? url : new Request(`http://localhost${url}`, options)
    const chemin = new URL(requete.url).pathname
    const cle = `${requete.method} ${chemin}`
    appels.push({
      cle,
      query: new URL(requete.url).search,
      corps: await lireCorps(requete),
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

/** Choisit un fichier dans un champ <input type="file"> (jsdom ne sait pas le faire seul). */
export async function choisirFichier(
  champ: { element: Element; trigger: (e: string) => Promise<void> },
  nom = 'photo.jpg',
) {
  const fichier = new File(['x'], nom, { type: 'image/jpeg' })
  Object.defineProperty(champ.element, 'files', { value: [fichier], configurable: true })
  await champ.trigger('change')
  return fichier
}
