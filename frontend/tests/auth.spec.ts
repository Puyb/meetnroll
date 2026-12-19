import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { appliquerLangue, i18n } from '@/i18n'
import { destinationSure } from '@/navigation'
import { installerGardes, routes } from '@/router'
import { useAuthStore } from '@/stores/auth'

const MOI = {
  id: 1,
  email: 'alice@example.com',
  email_verifie: true,
  langue: 'fr',
  est_admin: false,
}

type Reponse = { status: number; body: unknown }

/** Simule fetch : une file de reponses par « METHODE chemin ». */
function simulerFetch(reponses: Record<string, Reponse[]>) {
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
    return new Response(JSON.stringify(r.body), {
      status: r.status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', espion)
  return appels
}

const NON_CONNECTE: Reponse = {
  status: 401,
  body: { status: 401, data: { flows: [] }, meta: { is_authenticated: false } },
}
const CONNECTE: Reponse = {
  status: 200,
  body: { status: 200, data: { user: { id: 1 } }, meta: { is_authenticated: true } },
}

describe('store auth', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    appliquerLangue('fr')
  })
  afterEach(() => vi.unstubAllGlobals())

  it('inscription : flux verify_email en attente, puis connexion apres le code', async () => {
    const appels = simulerFetch({
      'POST /_allauth/browser/v1/auth/signup': [
        {
          status: 401,
          body: {
            status: 401,
            data: { flows: [{ id: 'verify_email', is_pending: true }] },
            meta: { is_authenticated: false },
          },
        },
      ],
      'POST /_allauth/browser/v1/auth/email/verify': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: MOI }],
    })
    const auth = useAuthStore()
    await auth.inscrire('alice@example.com', true)
    expect(auth.verificationEnAttente).toBe(true)
    expect(auth.connecte).toBe(false)
    expect(appels[0]!.corps).toEqual({ email: 'alice@example.com', majeur: true, langue: 'fr' })

    await auth.verifierEmail('ABC123')
    expect(appels[1]!.corps).toEqual({ key: 'ABC123' })
    expect(auth.connecte).toBe(true)
    expect(auth.verificationEnAttente).toBe(false)
    expect(auth.moi?.email).toBe('alice@example.com')
  })

  it('connexion par code', async () => {
    simulerFetch({
      'POST /_allauth/browser/v1/auth/code/request': [
        {
          status: 401,
          body: { status: 401, data: { flows: [{ id: 'login_by_code', is_pending: true }] } },
        },
      ],
      'POST /_allauth/browser/v1/auth/code/confirm': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: MOI }],
    })
    const auth = useAuthStore()
    await auth.demanderCode('alice@example.com')
    expect(auth.codeConnexionEnAttente).toBe(true)
    await auth.confirmerCode('XYZ789')
    expect(auth.connecte).toBe(true)
  })

  it('envoie le jeton CSRF lu dans le cookie configure', async () => {
    document.body.innerHTML = `<script id="mnr-config" type="application/json">{"csrfCookieName": "autre_csrf"}</script>`
    // (jsdom refuse les cookies __Host- en HTTP : un autre nom montre qu'il vient de la config)
    document.cookie = 'autre_csrf=jeton-secret'
    const appels = simulerFetch({ 'POST /_allauth/browser/v1/auth/code/request': [NON_CONNECTE] })
    await useAuthStore().demanderCode('a@example.com')
    expect(appels[0]!.entetes['x-csrftoken']).toBe('jeton-secret')
    document.cookie = 'autre_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
  })

  it('deconnexion', async () => {
    simulerFetch({ 'DELETE /_allauth/browser/v1/auth/session': [NON_CONNECTE] })
    const auth = useAuthStore()
    auth.moi = { ...MOI }
    await auth.deconnecter()
    expect(auth.connecte).toBe(false)
  })
})

describe('gardes de route', () => {
  afterEach(() => vi.unstubAllGlobals())

  async function monter(chemin: string) {
    const pinia = createPinia()
    setActivePinia(pinia)
    const routeur = createRouter({ history: createMemoryHistory(), routes })
    installerGardes(routeur)
    mount(App, { global: { plugins: [pinia, i18n, routeur, PrimeVue] } })
    await routeur.push(chemin)
    await flushPromises()
    return routeur
  }

  it('redirige un visiteur vers la connexion avec next', async () => {
    simulerFetch({ 'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE] })
    const routeur = await monter('/compte')
    expect(routeur.currentRoute.value.path).toBe('/connexion')
    expect(routeur.currentRoute.value.query.next).toBe('/compte')
  })

  it('laisse passer un membre connecte', async () => {
    simulerFetch({
      'GET /_allauth/browser/v1/auth/session': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: MOI }],
    })
    const routeur = await monter('/compte')
    expect(routeur.currentRoute.value.path).toBe('/compte')
  })

  it('redirige un compte non verifie (requiresVerifiedEmail)', async () => {
    simulerFetch({
      'GET /_allauth/browser/v1/auth/session': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: { ...MOI, email_verifie: false } }],
    })
    const pinia = createPinia()
    setActivePinia(pinia)
    const routeur = createRouter({
      history: createMemoryHistory(),
      routes: [
        ...routes.slice(0, -1),
        {
          path: '/protegee',
          component: { template: '<p />' },
          meta: { requiresVerifiedEmail: true },
        },
      ],
    })
    installerGardes(routeur)
    await routeur.push('/protegee')
    expect(routeur.currentRoute.value.path).toBe('/compte/verification')
    expect(routeur.currentRoute.value.query.next).toBe('/protegee')
  })
})

describe('destination apres connexion', () => {
  it('refuse les redirections externes', () => {
    expect(destinationSure('/admin/')).toBe('/admin/')
    expect(destinationSure('/courses/xyz?a=1')).toBe('/courses/xyz?a=1')
    expect(destinationSure('https://pirate.example')).toBe('/')
    expect(destinationSure('//pirate.example')).toBe('/')
    expect(destinationSure(undefined)).toBe('/')
  })
})
