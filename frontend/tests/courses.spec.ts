import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { conditionsCategorie } from '@/courses/format'
import { i18n } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const CARTE = {
  uid: 'roller-6h',
  nom: 'Roller 6h',
  logo: null,
  date_course: '2027-06-12',
  ville: 'Lyon',
  pays: 'FR',
  periode: 'ouverte',
  nb_equipiers: 14,
  nb_equipes: 1,
}

const DETAIL = {
  ...CARTE,
  organisateur: 'Rollers de Lyon',
  url: 'https://exemple.org',
  url_inscription: '',
  description: 'Une belle course.',
  date_fermeture_inscriptions: '2027-05-01',
  epreuves: [
    {
      nom: '6h',
      categories: [
        {
          nom: 'Vétéran',
          code: 'VEX',
          min_equipiers: 3,
          max_equipiers: 5,
          min_age: 35,
          max_age: null,
          sexe: '',
          patins: 'indifferent',
          description: '',
        },
        {
          nom: 'Duo femme',
          code: 'DUF',
          min_equipiers: 2,
          max_equipiers: 2,
          min_age: 18,
          max_age: null,
          sexe: 'F',
          patins: 'quad',
          description: 'Règle en plus',
        },
      ],
    },
  ],
}

describe('accueil', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('affiche une carte par course avec compteurs et boutons', async () => {
    simulerFetch({
      'GET /api/v1/courses': [
        {
          status: 200,
          body: [
            CARTE,
            { ...CARTE, uid: 'autre', nb_equipiers: 0, nb_equipes: 0, periode: 'close' },
          ],
        },
      ],
    })
    const { wrapper } = await monterApp('/')
    await flushPromises()
    const cartes = wrapper.findAll('[data-test="carte-course"]')
    expect(cartes).toHaveLength(2)
    const premiere = cartes[0]!
    expect(premiere.text()).toContain('Roller 6h')
    expect(premiere.text()).toContain('12 juin 2027')
    expect(premiere.text()).toContain('Lyon, France')
    expect(premiere.find('[data-test="compteurs"]').text()).toBe(
      '14 équipiers cherchent une équipe · 1 équipe a des places',
    )
    expect(premiere.find('[data-test="bouton-equipes"]').attributes('href')).toBe(
      '/courses/roller-6h/equipes',
    )
    expect(premiere.find('[data-test="bouton-equipiers"]').attributes('href')).toBe(
      '/courses/roller-6h/equipiers',
    )
    expect(premiere.find('[data-test="inscriptions-closes"]').exists()).toBe(false)
    const seconde = cartes[1]!
    expect(seconde.find('[data-test="compteurs"]').text()).toBe(
      "Aucun équipier ne cherche d'équipe · Aucune équipe n'a de place",
    )
    expect(seconde.find('[data-test="inscriptions-closes"]').exists()).toBe(true)
  })

  it('affiche un etat vide', async () => {
    simulerFetch({ 'GET /api/v1/courses': [{ status: 200, body: [] }] })
    const { wrapper } = await monterApp('/')
    await flushPromises()
    expect(wrapper.find('[data-test="aucune-course"] a').attributes('href')).toBe(
      '/mes-courses/nouvelle',
    )
  })

  it('traduit les cartes en anglais', async () => {
    appliquerLangue('en')
    simulerFetch({ 'GET /api/v1/courses': [{ status: 200, body: [CARTE] }] })
    const { wrapper } = await monterApp('/')
    await flushPromises()
    expect(wrapper.text()).toContain('June 12, 2027')
    expect(wrapper.find('[data-test="compteurs"]').text()).toBe(
      '14 skaters looking for a team · 1 team with open spots',
    )
  })
})

describe('page de course', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  async function monter(reponse: { status: number; body: unknown }, groupes: unknown[] = []) {
    simulerFetch({
      'GET /api/v1/courses/roller-6h': [reponse],
      'GET /api/v1/courses/roller-6h/groupes': [{ status: 200, body: groupes }],
    })
    const { wrapper } = await monterApp('/courses/roller-6h')
    await flushPromises()
    return wrapper
  }

  it('course ouverte : liens de publication et categories par epreuve', async () => {
    const wrapper = await monter({ status: 200, body: DETAIL })
    expect(wrapper.find('[data-test="page-course"]').text()).toContain(
      'Organisée par Rollers de Lyon',
    )
    expect(wrapper.find('[data-test="liens-publier"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="inscriptions-closes"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="lien-inscription"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="epreuve"]').text()).toBe('6h')
    const categories = wrapper.find('[data-test="categories"]').text()
    expect(categories).toContain('Vétéran — 3 à 5 équipiers · 35 ans et plus')
    expect(categories).toContain('Duo femme — 2 équipiers · 18 ans et plus · Femmes · Quad')
    expect(categories).toContain('Règle en plus')
  })

  it('course ouverte : equipiers qui cherchent, par categorie', async () => {
    const wrapper = await monter({ status: 200, body: DETAIL }, [
      {
        categorie: { id: 12, code: 'PX', nom: 'Prestige mixte', epreuve: '24h' },
        nb_equipiers: 9,
        langue_principale: 'fr',
        nb_langue_principale: 6,
      },
      {
        categorie: { id: 13, code: 'PF', nom: 'Prestige femmes', epreuve: '24h' },
        nb_equipiers: 3,
        langue_principale: 'nl',
        nb_langue_principale: 2,
      },
    ])
    const lignes = wrapper.findAll('[data-test="groupe"]').map((l) => l.text())
    expect(lignes[0]).toBe('9 équipiers cherchent en Prestige mixte (dont 6 francophones)')
    expect(lignes[1]).toBe('3 équipiers cherchent en Prestige femmes (dont 2 parlant néerlandais)')
    expect(wrapper.find('[data-test="groupe"] a').attributes('href')).toBe(
      '/courses/roller-6h/equipiers?categorie=12',
    )
  })

  it('course close : bandeau et aucun lien de publication', async () => {
    const wrapper = await monter({ status: 200, body: { ...DETAIL, periode: 'close' } })
    expect(wrapper.find('[data-test="inscriptions-closes"]').text()).toContain('1 mai 2027')
    expect(wrapper.find('[data-test="liens-publier"]').exists()).toBe(false)
  })

  it('course terminee (410)', async () => {
    const wrapper = await monter({
      status: 410,
      body: { uid: 'roller-6h', nom: 'Roller 6h', date_course: '2027-06-12', periode: 'terminee' },
    })
    expect(wrapper.find('[data-test="course-terminee"]').text()).toContain(
      'Cette course est terminée',
    )
  })

  it('course introuvable (404)', async () => {
    const wrapper = await monter({ status: 404, body: { detail: 'Not Found' } })
    expect(wrapper.find('[data-test="page-introuvable"]').exists()).toBe(true)
  })
})

describe('conditionsCategorie', () => {
  it('combine les bornes', () => {
    const t = i18n.global.t
    appliquerLangue('fr')
    const base = { min_equipiers: 4, max_equipiers: 10, sexe: '', patins: 'indifferent' }
    expect(conditionsCategorie({ ...base, min_age: 12, max_age: 17 }, t)).toEqual([
      '4 à 10 équipiers',
      '12 à 17 ans',
    ])
    expect(conditionsCategorie({ ...base, max_age: 17, sexe: 'X' }, t)).toEqual([
      '4 à 10 équipiers',
      '17 ans et moins',
      'Mixte',
    ])
    expect(conditionsCategorie({ ...base, min_equipiers: 1, max_equipiers: 1 }, t)).toEqual([
      '1 équipier',
    ])
  })
})
