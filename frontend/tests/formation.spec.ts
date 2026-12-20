import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { annonceVide, corpsAnnonce } from '@/annonces/types'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const categorie = (id: number, nom: string, sexe: string) => ({
  id,
  nom,
  code: `C${id}`,
  min_equipiers: 2,
  max_equipiers: 6,
  min_age: null,
  max_age: null,
  sexe,
  patins: 'indifferent',
  description: '',
})

const COURSE = {
  uid: 'roller',
  nom: 'Roller 24h',
  date_course: '2027-06-12',
  date_fermeture_inscriptions: '2027-05-01',
  periode: 'ouverte',
  ville: 'Le Mans',
  pays: 'FR',
  organisateur: 'Asso',
  url: '',
  url_inscription: '',
  description: '',
  logo_url: null,
  nb_equipiers: 0,
  nb_equipes: 0,
  epreuves: [{ nom: '24h', categories: [categorie(1, 'Mixte', 'X'), categorie(2, 'Hommes', 'H')] }],
}

const PREREMPLISSAGE = {
  valeurs: {
    nom: '',
    nom_capitaine_public: 'Zoé',
    pays: 'FR',
    ville: '',
    region: '',
    site_web: '',
    presentation: '',
    langues_acceptees: ['fr'],
    niveau: 'confirme',
    pratiques: ['endurance'],
    experience_endurance: '',
    courses_passees: '',
    categories: [1],
    places: 5,
    objectif: 'fun',
    participations_course: '',
    meilleur_temps: '',
    message: 'Motivée',
    publique: true,
  },
  categories_possibles: [{ id: 1, code: 'C1', nom: 'Mixte', epreuve: '24h' }],
  annonce_equipe_existante: null,
}

describe('Lancer une equipe en formation', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('preremplit, limite les categories et redirige apres le lancement', async () => {
    const appels = simulerFetch({
      'GET /api/v1/moi/annonces-equipiers/9': [
        { status: 200, body: { id: 9, course_uid: 'roller' } },
      ],
      'GET /api/v1/annonces-equipiers/9/lancer-equipe': [{ status: 200, body: PREREMPLISSAGE }],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/referentiels': [{ status: 404, body: {} }],
      'POST /api/v1/annonces-equipiers/9/lancer-equipe': [{ status: 201, body: { id: 33 } }],
      'GET /api/v1/moi/annonces': [{ status: 200, body: [] }],
      'GET /api/v1/suggestions/nouvelles': [{ status: 200, body: { total: 0 } }],
    })
    const { wrapper, routeur } = await monterApp('/moi/annonces/equipier/9/lancer-equipe')
    await flushPromises()
    const formulaire = wrapper.find('[data-test="form-lancer"]')
    expect(formulaire.text()).toContain('Mixte')
    expect(formulaire.text()).not.toContain('Hommes')
    expect(formulaire.find('[data-test="composition"]').exists()).toBe(false)
    await wrapper.find('#ep-nom').setValue('Les Nouvelles')
    await formulaire.trigger('submit')
    await vi.waitFor(
      () => expect(routeur.currentRoute.value.fullPath).toBe('/moi/annonces?lancee=33'),
      { timeout: 3000 },
    )
    await flushPromises()
    const corps = appels.find((a) => a.cle.startsWith('POST'))?.corps as Record<string, unknown>
    expect(corps.nom).toBe('Les Nouvelles')
    expect(corps.categories).toEqual([1])
    expect(corps.places).toBe(5)
    expect(corps.message).toBe('Motivée')
    expect(routeur.currentRoute.value.fullPath).toBe('/moi/annonces?lancee=33')
    expect(wrapper.find('[data-test="message"]').text()).toContain('Votre équipe est en ligne')
  })

  it('renvoie vers l annonce d equipe existante', async () => {
    simulerFetch({
      'GET /api/v1/moi/annonces-equipiers/9': [
        { status: 200, body: { id: 9, course_uid: 'roller' } },
      ],
      'GET /api/v1/annonces-equipiers/9/lancer-equipe': [
        { status: 200, body: { ...PREREMPLISSAGE, annonce_equipe_existante: 4 } },
      ],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/referentiels': [{ status: 404, body: {} }],
      'GET /api/v1/suggestions/nouvelles': [{ status: 200, body: { total: 0 } }],
    })
    const { wrapper } = await monterApp('/moi/annonces/equipier/9/lancer-equipe')
    await flushPromises()
    expect(wrapper.find('[data-test="equipe-existante"] a').attributes('href')).toBe(
      '/moi/annonces/equipe/4',
    )
  })
})

describe('corpsAnnonce', () => {
  it('envoie la composition et la mention en formation de l equipe', () => {
    const corps = corpsAnnonce(
      { ...annonceVide(), places: 2, composition_h: 2, composition_f: 1, en_formation: true },
      'equipe',
    )
    expect(corps).toMatchObject({ composition_h: 2, composition_f: 1, en_formation: true })
    expect(corpsAnnonce(annonceVide(), 'equipier')).not.toHaveProperty('composition_h')
  })
})
