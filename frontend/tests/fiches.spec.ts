import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'
import { REFERENTIELS } from './profils.spec'

const COURSE = {
  uid: 'roller',
  nom: 'Roller 6h',
  logo: null,
  date_course: '2027-06-12',
  ville: 'Lyon',
  pays: 'FR',
  periode: 'ouverte',
  nb_equipiers: 1,
  nb_equipes: 0,
  organisateur: 'X',
  url: 'https://x.org',
  url_inscription: '',
  description: '',
  date_fermeture_inscriptions: '2027-05-01',
  epreuves: [],
}

const FICHE = {
  id: 9,
  course_uid: 'roller',
  categories: [],
  categories_possibles: [{ id: 1, code: 'OPN', nom: 'Ouverte', epreuve: '6h' }],
  objectif: 'fun',
  participations_course: '',
  meilleur_temps: '12 tours',
  message: 'Motivée !',
  publiee_le: null,
  est_auteur: false,
  listee: true,
  profil: {
    id: 1,
    pseudo: 'Zoé',
    sexe: 'F',
    langues: ['fr'],
    pratiques: ['endurance'],
    niveau: 'confirme',
    patins: 'quad',
    club: 'RC Lyon',
    experience_endurance: '',
    courses_passees: '',
    presentation: 'Bonjour',
    photo_url: null,
  },
}

describe('fiche d équipier', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  async function monter(fiche: object, course = COURSE) {
    simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/courses/roller': [{ status: 200, body: course }],
      'GET /api/v1/annonces-equipiers/9': [{ status: 'id' in fiche ? 200 : 404, body: fiche }],
    })
    const { wrapper } = await monterApp('/courses/roller/equipiers/9')
    await flushPromises()
    return wrapper
  }

  it('affiche le profil, les categories possibles et le bouton contacter', async () => {
    const wrapper = await monter(FICHE)
    const texte = wrapper.find('[data-test="fiche-equipier"]').text()
    expect(texte).toContain('Zoé')
    expect(texte).toContain('Femme')
    expect(texte).toContain('RC Lyon')
    expect(wrapper.find('[data-test="categories-possibles"]').text()).toBe('Ouverte')
    expect(wrapper.find('[data-test="contacter"]').attributes('href')).toBe(
      '/courses/roller/equipiers/9/contacter',
    )
  })

  it('auteur : modifier et bandeau d apercu', async () => {
    const wrapper = await monter({ ...FICHE, est_auteur: true, listee: false })
    expect(wrapper.find('[data-test="modifier"]').attributes('href')).toBe(
      '/moi/annonces/equipier/9',
    )
    expect(wrapper.find('[data-test="apercu"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="contacter"]').exists()).toBe(false)
  })

  it('inscriptions closes : contact desactive', async () => {
    const wrapper = await monter(FICHE, { ...COURSE, periode: 'close' })
    expect(wrapper.find('[data-test="contacter-desactive"]').attributes('disabled')).toBeDefined()
  })

  it('404 : annonce introuvable', async () => {
    const wrapper = await monter({ detail: 'Not Found' })
    expect(wrapper.find('[data-test="page-introuvable"]').exists()).toBe(true)
  })
})
