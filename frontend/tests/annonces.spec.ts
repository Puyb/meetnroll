import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import { annonceVide, type Eligibilite } from '@/annonces/types'
import type { CoursePublic } from '@/courses/types'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import { appliquerLangue, i18n } from '@/i18n'
import { choisirFichier, monterApp, simulerFetch } from './aides'
import { REFERENTIELS } from './profils.spec'

function cat(id: number, nom: string) {
  return {
    id,
    nom,
    code: `C${id}`,
    min_equipiers: 2,
    max_equipiers: 5,
    min_age: null,
    max_age: null,
    sexe: '',
    patins: 'indifferent',
    description: '',
  }
}

const COURSE: CoursePublic = {
  uid: 'roller',
  nom: 'Roller 6h',
  logo: null,
  date_course: '2027-06-12',
  ville: 'Lyon',
  pays: 'FR',
  periode: 'ouverte',
  nb_equipiers: 0,
  nb_equipes: 0,
  organisateur: 'X',
  url: 'https://x.org',
  url_inscription: '',
  description: '',
  date_fermeture_inscriptions: '2027-05-01',
  epreuves: [{ nom: '6h', categories: [cat(1, 'Ouverte'), cat(2, 'Vétéran')] }],
}

const ELIGIBILITE: Eligibilite[] = [
  { categorie_id: 1, code: 'C1', nom: 'Ouverte', epreuve: '6h', eligible: true, raisons: [] },
  {
    categorie_id: 2,
    code: 'C2',
    nom: 'Vétéran',
    epreuve: '6h',
    eligible: false,
    raisons: [{ code: 'age_min', valeur: 40 }],
  },
]

function monter(props: Record<string, unknown> = {}) {
  setActivePinia(createPinia())
  const valeur = ref(annonceVide())
  const wrapper = mount(FormAnnonce, {
    props: {
      modelValue: valeur.value,
      'onUpdate:modelValue': (v: typeof valeur.value) => (valeur.value = v),
      course: COURSE,
      type: 'equipier',
      eligibilite: ELIGIBILITE,
      erreurs: {},
      ...props,
    },
    global: { plugins: [i18n, PrimeVue] },
  })
  return { wrapper, valeur }
}

describe('FormAnnonce', () => {
  beforeEach(() => {
    appliquerLangue('fr')
    simulerFetch({ 'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }] })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('grise les categories non eligibles avec la raison', async () => {
    const { wrapper } = monter()
    await flushPromises()
    const categories = wrapper.findAll('[data-test="categorie"]')
    expect(categories[0]!.find('input').attributes('disabled')).toBeUndefined()
    expect(categories[1]!.find('input').attributes('disabled')).toBeDefined()
    expect(categories[1]!.find('[data-test="raison"]').text()).toBe('âge minimum 40 ans')
    expect(wrapper.text()).toContain('Aucune sélection = sans préférence.')
  })

  it('equipe : toutes les categories et les places', async () => {
    const { wrapper } = monter({ type: 'equipe', eligibilite: null })
    await flushPromises()
    expect(wrapper.findAll('[data-test="categorie"] input[disabled]')).toHaveLength(0)
    expect(wrapper.find('[data-test="places"]').exists()).toBe(true)
    expect(wrapper.text()).toContain("Publier l'annonce de mon équipe")
  })

  it('case publier cochee par defaut, mode integre sans bouton', async () => {
    const { wrapper, valeur } = monter({ integre: true })
    await flushPromises()
    expect(valeur.value.publique).toBe(true)
    expect(wrapper.find('[data-test="publique"] input').element).toHaveProperty('checked', true)
    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.find('[data-test="envoyer-annonce"]').exists()).toBe(false)
  })

  it('masque les categories si la course n en a pas', async () => {
    const { wrapper } = monter({ course: { ...COURSE, epreuves: [] } })
    await flushPromises()
    expect(wrapper.find('[data-test="categories"]').exists()).toBe(false)
  })
})

describe('publication d une annonce d equipier', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  function reponses(post: { status: number; body: unknown }) {
    return simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/moi/profil-equipier': [{ status: 200, body: { id: 1 } }],
      'GET /api/v1/courses/roller/eligibilite/moi': [{ status: 200, body: ELIGIBILITE }],
      'GET /api/v1/courses/roller/annonces-equipiers/preremplissage': [
        { status: 200, body: { categories: [1], objectif: 'fun' } },
      ],
      'POST /api/v1/courses/roller/annonces-equipiers': [post],
    })
  }

  it('preremplit puis publie', async () => {
    const appels = reponses({ status: 201, body: { id: 7, publique: true } })
    const { wrapper } = await monterApp('/courses/roller/publier/equipier')
    await flushPromises()
    await wrapper.find('form[data-test="form-annonce"]').trigger('submit')
    await flushPromises()
    const corps = appels.find((a) => a.cle.startsWith('POST'))!.corps
    expect(corps).toMatchObject({ categories: [1], objectif: 'fun', publique: true })
    expect(corps).not.toHaveProperty('places')
    expect(wrapper.find('[data-test="annonce-creee"]').text()).toContain('publiée')
  })

  function sansProfil(photo: { status: number; body: unknown }) {
    return simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/moi/profil-equipier': [{ status: 404, body: {} }],
      'POST /api/v1/moi/profil-equipier': [{ status: 201, body: { id: 1 } }],
      'POST /api/v1/moi/profil-equipier/photo': [photo],
      'GET /api/v1/courses/roller/eligibilite/moi': [{ status: 200, body: ELIGIBILITE }],
      'GET /api/v1/courses/roller/annonces-equipiers/preremplissage': [
        { status: 200, body: { categories: [] } },
      ],
    })
  }

  it('sans profil : la photo choisie est envoyee apres la creation du profil', async () => {
    const appels = sansProfil({ status: 200, body: { id: 1 } })
    const { wrapper } = await monterApp('/courses/roller/publier/equipier')
    await flushPromises()
    await choisirFichier(wrapper.find('[data-test="fichier-image"]'))
    await wrapper.find('form[data-test="form-equipier"]').trigger('submit')
    await flushPromises()
    const cles = appels.map((a) => a.cle)
    expect(cles.indexOf('POST /api/v1/moi/profil-equipier/photo')).toBeGreaterThan(
      cles.indexOf('POST /api/v1/moi/profil-equipier'),
    )
    const envoi = appels.find((a) => a.cle === 'POST /api/v1/moi/profil-equipier/photo')!
    expect((envoi.corps as Record<string, unknown>).photo).toMatchObject({ type: 'image/jpeg' })
    expect(wrapper.find('form[data-test="form-annonce"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="image-refusee"]').exists()).toBe(false)
  })

  it('sans profil : photo refusee signalee, annonce toujours proposee', async () => {
    sansProfil({
      status: 422,
      body: { detail: [{ loc: ['body', 'photo'], msg: 'Image trop lourde', type: 'x' }] },
    })
    const { wrapper } = await monterApp('/courses/roller/publier/equipier')
    await flushPromises()
    await choisirFichier(wrapper.find('[data-test="fichier-image"]'))
    await wrapper.find('form[data-test="form-equipier"]').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[data-test="image-refusee"]').text()).toContain('Image trop lourde')
    expect(wrapper.find('form[data-test="form-annonce"]').exists()).toBe(true)
  })

  it('propose de modifier l annonce existante (409)', async () => {
    reponses({
      status: 409,
      body: { detail: 'x', code: 'annonce_existante', id: 42 },
    })
    const { wrapper } = await monterApp('/courses/roller/publier/equipier')
    await flushPromises()
    await wrapper.find('form[data-test="form-annonce"]').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[data-test="annonce-existante"] a').attributes('href')).toBe(
      '/moi/annonces/equipier/42',
    )
  })
})
