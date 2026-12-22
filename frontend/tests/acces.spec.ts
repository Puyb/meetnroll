import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { appliquerLangue, i18n } from '@/i18n'
import { installerGardes, routes } from '@/router'
import { simulerFetch, type Reponse } from './aides'

const NON_CONNECTE: Reponse = {
  status: 401,
  body: { status: 401, data: { flows: [] }, meta: { is_authenticated: false } },
}
const VERIFICATION_EN_ATTENTE: Reponse = {
  status: 401,
  body: {
    status: 401,
    data: { flows: [{ id: 'verify_email', is_pending: true }] },
    meta: { is_authenticated: false },
  },
}
const CONNECTE: Reponse = {
  status: 200,
  body: { status: 200, data: { user: { id: 1 } }, meta: { is_authenticated: true } },
}
const MOI = { id: 1, email: 'zoe@example.com', email_verifie: true, langue: 'fr', est_admin: false }
const PUBLIER = '/courses/roller/publier/equipier'

async function monter(chemin: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const routeur = createRouter({ history: createMemoryHistory(), routes })
  installerGardes(routeur)
  const wrapper = mount(App, { global: { plugins: [pinia, i18n, routeur, PrimeVue] } })
  await routeur.push(chemin)
  await flushPromises()
  return { wrapper, routeur }
}

describe('Creer un compte ou se connecter sur une seule page', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it("« Publier mon annonce » sans compte : les deux blocs, l'inscription en premier", async () => {
    simulerFetch({ 'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE] })
    const { wrapper, routeur } = await monter(PUBLIER)
    expect(routeur.currentRoute.value.path).toBe('/inscription')
    expect(routeur.currentRoute.value.query.next).toBe(PUBLIER)
    expect(wrapper.find('[data-test="bloc-inscription"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="bloc-connexion"]').exists()).toBe(true)
    expect(wrapper.find('.mnr-acces-connexion-dabord').exists()).toBe(false)
    expect(wrapper.text()).toContain('vous reviendrez ensuite directement à la page demandée')
  })

  it('« Candidater » et « Contacter » sans compte : /inscription, puis retour (Q33)', async () => {
    for (const chemin of [
      '/courses/roller/equipes/4/candidater',
      '/courses/roller/equipiers/7/contacter',
    ]) {
      simulerFetch({ 'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE] })
      const { wrapper, routeur } = await monter(chemin)
      expect(routeur.currentRoute.value.path).toBe('/inscription')
      expect(routeur.currentRoute.value.query.next).toBe(chemin)
      expect(wrapper.find('[data-test="bloc-inscription"]').exists()).toBe(true)
      wrapper.unmount()
      vi.unstubAllGlobals()
    }
  })

  it('le lien « Se connecter » de l’en-tête montre la connexion en premier', async () => {
    simulerFetch({ 'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE] })
    const { wrapper } = await monter('/connexion')
    expect(wrapper.find('.mnr-acces-connexion-dabord').exists()).toBe(true)
    expect(wrapper.find('[data-test="bloc-inscription"]').exists()).toBe(true)
  })

  it("inscription puis code : retour direct sur la page de l'annonce", async () => {
    const appels = simulerFetch({
      'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE],
      'POST /_allauth/browser/v1/auth/signup': [VERIFICATION_EN_ATTENTE],
      'POST /_allauth/browser/v1/auth/email/verify': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: MOI }],
      'GET /api/v1/courses/roller': [{ status: 404, body: {} }],
    })
    const { wrapper, routeur } = await monter(PUBLIER)
    const bloc = wrapper.find('[data-test="bloc-inscription"]')
    await bloc.find('[data-test="email-inscription"]').setValue('zoe@example.com')
    await bloc.find('#majeur').setValue(true)
    await bloc.find('#accepte_cgu').setValue(true)
    await bloc.trigger('submit')
    await flushPromises()

    const inscription = appels.find((a) => a.cle.endsWith('/auth/signup'))!
    expect(inscription.corps).toMatchObject({ email: 'zoe@example.com', suivant: PUBLIER })
    expect(wrapper.find('[data-test="etape-code"]').text()).toContain('zoe@example.com')
    expect(wrapper.find('[data-test="deja-un-compte"] a').attributes('href')).toBe(
      `/connexion?next=${PUBLIER}`,
    )

    await wrapper.find('[data-test="code"]').setValue('ABC123')
    await wrapper.find('[data-test="etape-code"]').trigger('submit')
    await vi.waitFor(() => expect(routeur.currentRoute.value.fullPath).toBe(PUBLIER))
  })

  it('connexion : le code est demande avec la page de destination', async () => {
    const appels = simulerFetch({
      'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE],
      'POST /_allauth/browser/v1/auth/code/request': [
        {
          status: 401,
          body: { status: 401, data: { flows: [{ id: 'login_by_code', is_pending: true }] } },
        },
      ],
    })
    const { wrapper, routeur } = await monter(PUBLIER)
    const bloc = wrapper.find('[data-test="bloc-connexion"]')
    await bloc.find('[data-test="email-connexion"]').setValue('zoe@example.com')
    await bloc.trigger('submit')
    await flushPromises()
    const demande = appels.find((a) => a.cle.endsWith('/auth/code/request'))!
    expect(demande.corps).toEqual({ email: 'zoe@example.com', suivant: PUBLIER })
    await vi.waitFor(() => expect(routeur.currentRoute.value.path).toBe('/connexion/code'))
    expect(routeur.currentRoute.value.query.next).toBe(PUBLIER)
  })

  it('code de connexion accepte mais adresse non verifiee : page de verification, pas « code expire »', async () => {
    const appels = simulerFetch({
      'GET /_allauth/browser/v1/auth/session': [NON_CONNECTE],
      'POST /_allauth/browser/v1/auth/code/confirm': [VERIFICATION_EN_ATTENTE],
      'POST /_allauth/browser/v1/auth/email/verify': [CONNECTE],
      'GET /api/v1/moi': [{ status: 200, body: MOI }],
      'GET /api/v1/courses/roller': [{ status: 404, body: {} }],
    })
    const { wrapper, routeur } = await monter(`/connexion/code?next=${encodeURIComponent(PUBLIER)}`)
    await wrapper.find('[data-test="code"]').setValue('CODE01')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    await vi.waitFor(() => expect(routeur.currentRoute.value.path).toBe('/compte/verification'))
    expect(routeur.currentRoute.value.query.next).toBe(PUBLIER)
    expect(wrapper.text()).not.toContain('expiré')

    await wrapper.find('[data-test="code"]').setValue('CODE02')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const verification = appels.find((a) => a.cle.endsWith('/auth/email/verify'))!
    expect(verification.corps).toEqual({ key: 'CODE02' })
    await vi.waitFor(() => expect(routeur.currentRoute.value.fullPath).toBe(PUBLIER))
  })

  it('page rechargee pendant la verification : on reste sur la saisie du code', async () => {
    simulerFetch({ 'GET /_allauth/browser/v1/auth/session': [VERIFICATION_EN_ATTENTE] })
    const { wrapper } = await monter(`/inscription?next=${encodeURIComponent(PUBLIER)}`)
    expect(wrapper.find('[data-test="etape-code"]').exists()).toBe(true)
    await wrapper.find('[data-test="recommencer"]').trigger('click')
    expect(wrapper.find('[data-test="bloc-inscription"]').exists()).toBe(true)
  })
})
