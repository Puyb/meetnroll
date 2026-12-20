import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const STATS = {
  annonces_equipiers: { publiques: 3, privees: 1 },
  annonces_equipes: 2,
  places_offertes: 5,
  equipes_en_formation: 1,
  conversations_ouvertes: 4,
  conversations_avec_reponse: 2,
  conversations_conclues: 1,
  conversations_refusees: 1,
  categories: [
    { nom: 'Mixte', epreuve: '24h', equipiers: 3, equipes: 1, places: 3 },
    { nom: 'Femmes', epreuve: '24h', equipiers: 1, equipes: 1, places: 2 },
  ],
  statuts_equipiers: { active: 4, desactivee: 0, pourvue: 1, expiree: 0, suspendue: 0 },
  statuts_equipes: { active: 2, desactivee: 0, pourvue: 0, expiree: 0, suspendue: 0 },
  evolution: [
    {
      semaine: '2026-11-30',
      annonces_equipiers: 2,
      annonces_equipes: 1,
      conversations: 1,
      conclues: 0,
    },
    {
      semaine: '2026-12-07',
      annonces_equipiers: 3,
      annonces_equipes: 1,
      conversations: 3,
      conclues: 1,
    },
  ],
}

describe('Statistiques de la course', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('affiche chiffres, tableau par categorie, courbe et lien CSV', async () => {
    simulerFetch({ 'GET /api/v1/courses/roller/statistiques': [{ status: 200, body: STATS }] })
    const { wrapper } = await monterApp('/mes-courses/roller/statistiques')
    await flushPromises()
    expect(wrapper.find('[data-test="chiffre-equipiers"]').text()).toContain('4')
    expect(wrapper.find('[data-test="chiffre-equipiers"]').text()).toContain(
      '3 publiques · 1 privées',
    )
    expect(wrapper.find('[data-test="chiffre-places"]').text()).toContain('5')
    expect(wrapper.find('[data-test="tableau-categories"]').text()).toContain('Mixte')
    expect(wrapper.findAll('[data-test="courbe"] polyline')).toHaveLength(4)
    expect(wrapper.find('[data-test="csv"]').attributes('href')).toBe(
      '/api/v1/courses/roller/statistiques.csv',
    )
  })

  it('refuse un autre membre', async () => {
    simulerFetch({ 'GET /api/v1/courses/roller/statistiques': [{ status: 403, body: {} }] })
    const { wrapper } = await monterApp('/mes-courses/roller/statistiques')
    await flushPromises()
    expect(wrapper.text()).toContain('réservées au propriétaire')
  })
})
