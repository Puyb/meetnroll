import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const EQUIPE = {
  id: 7,
  course_uid: 'roller',
  categories: [],
  objectif: 'fun',
  participations_course: '',
  meilleur_temps: '',
  message: '',
  publiee_le: null,
  places: 2,
  sexe_recherche: 'indifferent',
  composition_h: null,
  composition_f: null,
  profil: { id: 3, nom: 'Les Rouleurs', logo_url: null, langues_acceptees: ['fr'] },
}

function groupe(publique: boolean) {
  return {
    annonce: {
      type: 'equipier',
      id: 1,
      libelle: '',
      course_uid: 'roller',
      course_nom: 'Roller 6h',
      publique,
    },
    suggestions: [
      {
        id: 42,
        score: 85,
        nouvelle: true,
        explication: {
          criteres: [
            { critere: 'objectif', proximite: 'identique', points: 50 },
            { critere: 'niveau', proximite: 'proche', points: 15 },
            { critere: 'experience', proximite: 'non_renseigne', points: 0 },
          ],
          categories_communes: [{ id: 1, code: 'SNX', nom: 'Sénior mixte', epreuve: '24h' }],
          langues_communes: ['fr'],
        },
        cible: { type: 'equipe', equipe: EQUIPE, equipier: null },
      },
    ],
  }
}

describe('Suggestions', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('affiche l explication, marque comme vues, masque avec annulation', async () => {
    const appels = simulerFetch({
      'GET /api/v1/suggestions': [{ status: 200, body: [groupe(false)] }],
      'GET /api/v1/suggestions/nouvelles': [{ status: 200, body: { total: 1 } }],
      'GET /api/v1/referentiels': [{ status: 404, body: {} }],
      'POST /api/v1/suggestions/vues': [{ status: 204, body: null }],
      'POST /api/v1/suggestions/42/ecarter': [{ status: 204, body: null }],
      'DELETE /api/v1/suggestions/42/ecarter': [{ status: 204, body: null }],
    })
    const { wrapper } = await monterApp('/moi/suggestions')
    await flushPromises()
    const carte = wrapper.find('[data-test="suggestion"]')
    expect(carte.find('[data-test="explication"]').text()).toContain('Même objectif')
    expect(carte.find('[data-test="explication"]').text()).toContain('Niveau proche')
    expect(carte.findAll('[data-test="explication"] li')).toHaveLength(2)
    expect(carte.find('[data-test="contacter"]').attributes('href')).toBe(
      '/courses/roller/equipes/7/candidater',
    )
    expect(wrapper.find('[data-test="bandeau-privee"]').exists()).toBe(true)
    expect(appels.find((a) => a.cle === 'POST /api/v1/suggestions/vues')?.corps).toEqual({
      ids: [42],
    })

    await carte.find('[data-test="ecarter"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="suggestion"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="toast-masquee"]').text()).toContain('Suggestion masquée')
    await wrapper.find('[data-test="annuler"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="suggestion"]').exists()).toBe(true)
    expect(appels.map((a) => a.cle)).toContain('DELETE /api/v1/suggestions/42/ecarter')
  })

  it('invite a creer une annonce sans annonce active', async () => {
    simulerFetch({
      'GET /api/v1/suggestions': [{ status: 200, body: [] }],
      'GET /api/v1/suggestions/nouvelles': [{ status: 200, body: { total: 0 } }],
      'GET /api/v1/referentiels': [{ status: 404, body: {} }],
    })
    const { wrapper } = await monterApp('/moi/suggestions')
    await flushPromises()
    expect(wrapper.find('[data-test="aucune-annonce"]').text()).toContain('Créez votre annonce')
  })
})
