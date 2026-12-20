import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { actionsDisponibles } from '@/annonces/actions'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

describe('actionsDisponibles', () => {
  it('suit la matrice de la fiche 2.7', () => {
    expect(actionsDisponibles('active', true, true)).toEqual([
      'modifier',
      'rendre-privee',
      'desactiver',
      'pourvue',
      'supprimer',
    ])
    expect(actionsDisponibles('active', false, true)).toContain('publier')
    expect(actionsDisponibles('desactivee', true, true)).toEqual([
      'reactiver',
      'modifier',
      'supprimer',
    ])
    expect(actionsDisponibles('desactivee', true, false)).toEqual(['modifier', 'supprimer'])
    expect(actionsDisponibles('pourvue', true, true)).toEqual(['rouvrir', 'supprimer'])
    expect(actionsDisponibles('pourvue', true, false)).toEqual(['supprimer'])
    expect(actionsDisponibles('expiree', true, true)).toEqual(['supprimer'])
    expect(actionsDisponibles('suspendue', true, true)).toEqual(['supprimer'])
  })
})

function annonce(id: number, statut: string) {
  return {
    id,
    course_uid: 'roller',
    categories: [],
    categories_possibles: [],
    objectif: 'fun',
    participations_course: '',
    meilleur_temps: '',
    message: '',
    publiee_le: null,
    publique: true,
    statut,
    confirmee_le: '2026-12-01T00:00:00Z',
    rappels_sans_reponse: 0,
    cree_le: '2026-12-01T00:00:00Z',
    profil: { id: 1, pseudo: 'Zoé' },
  }
}

const GROUPE = {
  course: {
    uid: 'roller',
    nom: 'Roller 6h',
    date_course: '2027-06-12',
    periode: 'ouverte',
    visible: true,
  },
  equipiers: [annonce(1, 'active')],
  equipes: [
    {
      ...annonce(2, 'suspendue'),
      places: 2,
      sexe_recherche: 'indifferent',
      profil: { id: 3, nom: 'Les Rapides' },
    },
  ],
}

describe('Mes annonces', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('affiche les actions selon le statut et confirme avant « j ai trouve »', async () => {
    const appels = simulerFetch({
      'GET /api/v1/moi/annonces': [{ status: 200, body: [GROUPE] }],
      'POST /api/v1/annonces-equipiers/1/pourvue': [{ status: 200, body: annonce(1, 'pourvue') }],
    })
    const confirmer = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { wrapper } = await monterApp('/moi/annonces')
    await flushPromises()
    const [active, suspendue] = wrapper.findAll('[data-test="mon-annonce"]')
    expect(active!.find('[data-test="action-modifier"]').attributes('href')).toBe(
      '/moi/annonces/equipier/1',
    )
    expect(active!.find('[data-test="action-pourvue"]').text()).toBe("J'ai trouvé une équipe")
    expect(suspendue!.findAll('[data-test="actions"] button').map((b) => b.text())).toEqual([
      'Supprimer',
    ])
    expect(suspendue!.text()).toContain('Suspendue par la modération.')
    expect(wrapper.find('[data-test="nav-espace"]').text()).toContain('Mes équipes')

    await active!.find('[data-test="action-pourvue"]').trigger('click')
    await flushPromises()
    expect(confirmer).toHaveBeenCalled()
    expect(appels.some((a) => a.cle === 'POST /api/v1/annonces-equipiers/1/pourvue')).toBe(true)
    expect(wrapper.find('[data-test="message"]').text()).toContain('nouvelle annonce')
  })

  it('n agit pas sans confirmation', async () => {
    const appels = simulerFetch({ 'GET /api/v1/moi/annonces': [{ status: 200, body: [GROUPE] }] })
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    const { wrapper } = await monterApp('/moi/annonces')
    await flushPromises()
    await wrapper.find('[data-test="action-supprimer"]').trigger('click')
    await flushPromises()
    expect(appels.filter((a) => a.cle.startsWith('DELETE'))).toHaveLength(0)
  })
})

describe('modération de ma course', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('liste signalees et a examiner sans donnee des signaleurs', async () => {
    const element = (type: string, extra = {}) => ({
      type,
      annonce_equipier: { id: 7, profil: { pseudo: 'Zoé' } },
      statut: 'active',
      signalements_actifs: 2,
      motifs: { spam: 2 },
      suspension: null,
      historique: [],
      ...extra,
    })
    simulerFetch({
      'GET /api/v1/courses/roller/moderation': [
        {
          status: 200,
          body: {
            a_traiter: 2,
            signalees: [element('equipier')],
            a_examiner: [
              element('equipier', {
                statut: 'suspendue',
                suspension: {
                  origine: 'auto_signalements',
                  motif: '',
                  par_moi: false,
                  cree_le: '',
                  levee_le: null,
                  maintenue_le: null,
                  a_examiner: true,
                  peut_reviser: true,
                },
              }),
            ],
            suspendues: [],
          },
        },
      ],
    })
    const { wrapper } = await monterApp('/mes-courses/roller/moderation')
    await flushPromises()
    expect(wrapper.find('[data-test="signalee"]').text()).toContain('Spam × 2')
    expect(wrapper.find('[data-test="signalee"] [data-test="suspendre"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="a-examiner"] [data-test="lever"]').exists()).toBe(true)
  })
})
