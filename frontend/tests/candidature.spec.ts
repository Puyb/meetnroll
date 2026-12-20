import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { choisirFichier, monterApp, simulerFetch, type Reponse } from './aides'
import { REFERENTIELS } from './profils.spec'

const COURSE = {
  uid: 'roller',
  nom: 'Roller 6h',
  logo: null,
  date_course: '2027-06-12',
  ville: 'Lyon',
  pays: 'FR',
  periode: 'ouverte',
  nb_equipiers: 0,
  nb_equipes: 1,
  organisateur: 'X',
  url: 'https://x.org',
  url_inscription: '',
  description: '',
  date_fermeture_inscriptions: '2027-05-01',
  epreuves: [],
}

function etat(valeur: string, extra = {}) {
  return {
    etat: valeur,
    cote: 'equipier',
    conversation_id: null,
    raison_refus: null,
    preremplissage: { categories: [] },
    profils_equipe: [],
    cible: {
      type: 'annonce_equipe',
      id: 4,
      course_uid: 'roller',
      course_nom: 'Roller 6h',
      nom: 'Les Rapides',
      places: 2,
      categories: ['Prestige mixte'],
    },
    ...extra,
  }
}

function monter(valeurEtat: object, post: Reponse = { status: 202, body: {} }) {
  const appels = simulerFetch({
    'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
    'GET /api/v1/candidatures/etat': [{ status: 200, body: valeurEtat }],
    'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
    'GET /api/v1/courses/roller/eligibilite/moi': [{ status: 200, body: [] }],
    'POST /api/v1/candidatures': [post],
    'POST /api/v1/candidatures/code': [{ status: 200, body: { ok: true } }],
    'GET /_allauth/browser/v1/auth/session': [
      {
        status: 200,
        body: { status: 200, data: { user: { id: 1 } }, meta: { is_authenticated: true } },
      },
    ],
    'GET /api/v1/moi': [
      {
        status: 200,
        body: { id: 1, email: 'z@x.fr', email_verifie: true, langue: 'fr', est_admin: false },
      },
    ],
  })
  return appels
}

describe('candidature en une étape', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('anonyme : tous les blocs, puis code sur la meme route', async () => {
    const appels = monter(etat('anonyme'))
    const { wrapper, routeur } = await monterApp('/courses/roller/equipes/4/candidater')
    await flushPromises()
    expect(wrapper.find('[data-test="cible"]').text()).toContain('Les Rapides')
    expect(wrapper.find('[data-test="bloc-compte"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="form-equipier"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="form-annonce"]').exists()).toBe(true)
    // case « publier » decochee par defaut dans ce parcours
    expect(wrapper.find('[data-test="publique"] input').element).toHaveProperty('checked', false)

    await wrapper.find('[data-test="email"]').setValue('zoe@example.com')
    await wrapper.find('[data-test="message"]').setValue('Bonjour !')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const envoi = appels.find((a) => a.cle === 'POST /api/v1/candidatures')!.corps as Record<
      string,
      unknown
    >
    const corps = envoi.donnees as Record<string, unknown>
    expect(envoi.photo).toBeUndefined()
    expect(corps).toMatchObject({ compte: { email: 'zoe@example.com' }, message: 'Bonjour !' })
    expect(corps).toHaveProperty('profil_equipier')
    expect(wrapper.find('[data-test="etape-code"]').exists()).toBe(true)
    expect(routeur.currentRoute.value.path).toBe('/courses/roller/equipes/4/candidater')

    await wrapper.find('[data-test="modifier-adresse"]').trigger('click')
    expect((wrapper.find('[data-test="email"]').element as HTMLInputElement).value).toBe(
      'zoe@example.com',
    )
    expect((wrapper.find('[data-test="message"]').element as HTMLTextAreaElement).value).toBe(
      'Bonjour !',
    )

    await wrapper.find('form').trigger('submit')
    await flushPromises()
    await wrapper.find('[data-test="code"]').setValue('ABC123')
    await wrapper.find('[data-test="valider-code"]').trigger('click')
    await flushPromises()
    expect(appels.find((a) => a.cle === 'POST /api/v1/candidatures/code')!.corps).toEqual({
      code: 'ABC123',
    })
    expect(wrapper.find('[data-test="envoye"]').text()).toContain('Les Rapides')
  })

  it('anonyme : la photo du profil part dans le multipart', async () => {
    const appels = monter(etat('anonyme'))
    const { wrapper } = await monterApp('/courses/roller/equipes/4/candidater')
    await flushPromises()
    const champ = wrapper.find('[data-test="form-equipier"] [data-test="fichier-image"]')
    await choisirFichier(champ)
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const envoi = appels.find((a) => a.cle === 'POST /api/v1/candidatures')!.corps as Record<
      string,
      unknown
    >
    expect(envoi.photo).toMatchObject({ type: 'image/jpeg' }) // fichier (nom perdu dans jsdom)
    expect(envoi).not.toHaveProperty('logo')
    expect(envoi.donnees).toHaveProperty('profil_equipier')
  })

  it('erreur sur la photo affichee sous le champ', async () => {
    monter(etat('anonyme'), {
      status: 422,
      body: { detail: [{ loc: ['body', 'profil_equipier.photo'], msg: 'Format refusé', type: 'x' }] },
    })
    const { wrapper } = await monterApp('/courses/roller/equipes/4/candidater')
    await flushPromises()
    await choisirFichier(wrapper.find('[data-test="fichier-image"]'))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[data-test="champ-image"]').text()).toContain('Format refusé')
  })

  it('pret : message seul et ouverture immediate (201)', async () => {
    monter(etat('pret'), {
      status: 201,
      body: { conversation_id: 12, verification_requise: false },
    })
    const { wrapper } = await monterApp('/courses/roller/equipes/4/candidater')
    await flushPromises()
    expect(wrapper.find('[data-test="bloc-compte"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="form-equipier"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="form-annonce"]').exists()).toBe(false)
    await wrapper.find('[data-test="message"]').setValue('Salut')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[data-test="envoye"] a').attributes('href')).toBe('/moi/messages/12')
  })

  it('refus affiche sans formulaire', async () => {
    monter(etat('pret', { raison_refus: 'course_fermee' }))
    const { wrapper } = await monterApp('/courses/roller/equipes/4/candidater')
    await flushPromises()
    expect(wrapper.find('[data-test="refus"]').text()).toContain('closes')
    expect(wrapper.find('form').exists()).toBe(false)
  })
})
