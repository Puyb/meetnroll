import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { segments } from '@/messagerie/textes'
import { monterApp, simulerFetch } from './aides'
import { REFERENTIELS } from './profils.spec'

describe('segments', () => {
  it('rend les URL cliquables sans HTML', () => {
    expect(segments('Voir https://exemple.org/a. Merci <b>')).toEqual([
      { texte: 'Voir ' },
      { texte: 'https://exemple.org/a', lien: 'https://exemple.org/a' },
      { texte: '. Merci <b>' },
    ])
  })
})

function detail(extra = {}) {
  return {
    id: 5,
    course: { id: 1, nom: 'Roller 6h', uid: 'roller' },
    mon_role: 'equipier',
    sens_initial: 'equipier_vers_equipe',
    statut: 'ouverte',
    autre: {
      membre_supprime: false,
      equipe: { id: 2, nom: 'Les Rapides', niveau: 'confirme', logo_url: null },
    },
    peut_ecrire: { possible: true, code: null },
    peut_accepter: { possible: true, code: null },
    peut_annuler_acceptation: { possible: false, code: 'conversation_close' },
    peut_refuser: { possible: true, code: null },
    j_ai_accepte: false,
    l_autre_a_accepte: false,
    conclue_le: null,
    refusee_le: null,
    refusee_par_moi: false,
    places_restantes: 2,
    archivee: false,
    a_bloque: false,
    ...extra,
  }
}

const MESSAGES = [
  {
    id: 2,
    moi: true,
    role_auteur: 'equipier',
    auteur_supprime: false,
    corps: 'Merci',
    source: 'web',
    piece_jointe_ignoree: false,
    cree_le: '2027-01-02T10:00:00Z',
  },
  {
    id: 1,
    moi: false,
    role_auteur: 'equipe',
    auteur_supprime: false,
    corps: 'Salut https://x.org',
    source: 'email',
    piece_jointe_ignoree: true,
    cree_le: '2027-01-01T10:00:00Z',
  },
]

async function monter(
  valeur: object,
  extra: Record<string, { status: number; body: unknown }[]> = {},
) {
  const appels = simulerFetch({
    'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
    'GET /api/v1/messagerie/conversations/5': [{ status: 200, body: valeur }],
    'GET /api/v1/messagerie/conversations/5/messages': [{ status: 200, body: MESSAGES }],
    'POST /api/v1/messagerie/conversations/5/lu': [{ status: 204, body: null }],
    'GET /api/v1/messagerie/non-lus': [{ status: 200, body: { total: 0 } }],
    // Integration enduroller non configuree (fiche 7.5) : bloc de transfert masque
    'GET /api/v1/integration/conversations/5/transfert': [{ status: 404, body: {} }],
    ...extra,
  })
  const { wrapper } = await monterApp('/moi/messages/5')
  await flushPromises()
  return { wrapper, appels }
}

describe('fil de conversation', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('affiche les messages dans l ordre et marque lu', async () => {
    const { wrapper, appels } = await monter(detail())
    const messages = wrapper.findAll('[data-test="message"]')
    expect(messages.map((m) => m.find('.mnr-texte').text())).toEqual([
      'Salut https://x.org',
      'Merci',
    ])
    expect(messages[0]!.find('a').attributes('rel')).toBe('nofollow noopener')
    expect(messages[0]!.text()).toContain('(pièce jointe non transmise)')
    expect(appels.some((a) => a.cle.endsWith('/lu'))).toBe(true)
    expect(wrapper.find('[data-test="accepter"]').text()).toBe('Rejoindre cette équipe')
  })

  it('au-delà de 100 messages : nouveaux messages détectés et plus anciens chargés', async () => {
    const message = (id: number) => ({
      ...MESSAGES[1]!,
      id,
      corps: `m${id}`,
      piece_jointe_ignoree: false,
    })
    // Du plus recent au plus ancien, comme l'API : 101 a 200, puis 102 a 201, puis 1 a 100.
    const page = (dernier: number) => Array.from({ length: 100 }, (_, i) => message(dernier - i))
    const { wrapper, appels } = await monter(detail(), {
      'POST /api/v1/messagerie/conversations/5/messages': [{ status: 201, body: { id: 201 } }],
      'GET /api/v1/messagerie/conversations/5/messages': [
        { status: 200, body: page(200) },
        { status: 200, body: page(201) },
        { status: 200, body: page(100) },
      ],
    })
    const lus = () => appels.filter((a) => a.cle.endsWith('/lu')).length
    expect(lus()).toBe(1)
    // J'envoie le 201e message : le fil est recharge (toujours 100 messages dans la page).
    await wrapper.find('form.mnr-saisie textarea').setValue('m201')
    await wrapper.find('form.mnr-saisie').trigger('submit')
    await flushPromises()
    expect(lus()).toBe(2) // meme nombre de messages, mais un nouveau : marque lu
    const textes = () => wrapper.findAll('[data-test="message"] .mnr-texte').map((m) => m.text())
    expect(textes().at(-1)).toBe('m201')
    expect(textes()).toHaveLength(101) // 101 garde, 102 a 201 recus

    await wrapper.find('[data-test="plus-anciens"]').trigger('click')
    await flushPromises()
    expect(appels.at(-1)!.query).toContain('avant=101')
    expect(textes()).toHaveLength(201)
    expect(textes()[0]).toBe('m1')
    expect(wrapper.find('[data-test="plus-anciens"]').exists()).toBe(true) // page pleine
  })

  it('proposition de l autre partie mise en avant, puis conclusion', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { wrapper } = await monter(detail({ l_autre_a_accepte: true }), {
      'POST /api/v1/messagerie/conversations/5/accepter': [
        {
          status: 200,
          body: detail({
            statut: 'conclue',
            places_restantes: 1,
            peut_refuser: { possible: false, code: 'conversation_close' },
          }),
        },
      ],
    })
    expect(wrapper.find('[data-test="proposition"]').text()).toContain('Les Rapides vous propose')
    await wrapper.find('[data-test="accepter"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="conclue"]').text()).toContain('Vous faites équipe !')
  })

  it('acceptation impossible : bouton desactive avec la raison', async () => {
    const { wrapper } = await monter(
      detail({ peut_accepter: { possible: false, code: 'plus_de_place' } }),
    )
    expect(wrapper.find('[data-test="accepter"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-test="raison-accepter"]').text()).toBe(
      "Plus de place dans l'équipe.",
    )
  })

  it('refusee : saisie masquee ; lecture seule : saisie desactivee', async () => {
    const refusee = await monter(
      detail({ statut: 'refusee', peut_ecrire: { possible: false, code: 'conversation_refusee' } }),
    )
    expect(refusee.wrapper.find('[data-test="refusee"]').exists()).toBe(true)
    expect(refusee.wrapper.find('[data-test="saisie"]').exists()).toBe(false)
    vi.unstubAllGlobals()
    const seule = await monter(
      detail({ peut_ecrire: { possible: false, code: 'conversation_lecture_seule' } }),
    )
    expect(seule.wrapper.find('[data-test="envoyer"]').attributes('disabled')).toBeDefined()
    expect(seule.wrapper.text()).toContain('lecture seule')
  })
})

describe('signalement', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('signale un message recu depuis le fil', async () => {
    const { wrapper, appels } = await monter(detail(), {
      'POST /api/v1/moderation/signalements': [{ status: 201, body: { id: 1, cree: true } }],
      'GET /_allauth/browser/v1/auth/session': [
        {
          status: 200,
          body: { status: 200, data: { user: { id: 1 } }, meta: { is_authenticated: true } },
        },
      ],
    })
    const { useAuthStore } = await import('@/stores/auth')
    useAuthStore().moi = {
      id: 1,
      email: 'x@y.z',
      email_verifie: true,
      langue: 'fr',
      est_admin: false,
    }
    const boutons = wrapper.findAll('[data-test="signaler"]')
    expect(boutons).toHaveLength(1) // seulement le message recu
    await boutons[0]!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('Signaler un contenu')
    expect(appels.filter((a) => a.cle.includes('signalements'))).toHaveLength(0)
  })
})

describe('transfert vers enduroller', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('exige le consentement puis transmet', async () => {
    const etat = { possible: true, equipe: 'Les Rouleurs', course: 'Roller 24h', transfert: null }
    const { wrapper, appels } = await monter(detail({ statut: 'conclue', mon_role: 'equipier' }), {
      'GET /api/v1/integration/conversations/5/transfert': [{ status: 200, body: etat }],
      'POST /api/v1/integration/conversations/5/transfert': [
        {
          status: 200,
          body: {
            ...etat,
            transfert: {
              etat: 'actif',
              consentement_le: '2026-12-20T10:00:00Z',
              expire_le: '2027-01-03T10:00:00Z',
            },
          },
        },
      ],
    })
    await wrapper.find('[data-test="ouvrir-transfert"]').trigger('click')
    expect(wrapper.find('[data-test="form-transfert"]').text()).toContain('Les Rouleurs')
    expect(wrapper.find('[data-test="transmettre"]').attributes('disabled')).toBeDefined()
    await wrapper.find('#tr-prenom').setValue('Zoé')
    await wrapper.find('#tr-nom').setValue('Durand')
    await wrapper.find('[data-test="consentement"] input').setValue(true)
    await wrapper.find('[data-test="form-transfert"]').trigger('submit')
    await flushPromises()
    const corps = appels.find((a) => a.cle.startsWith('POST /api/v1/integration'))?.corps
    expect(corps).toEqual({ nom: 'Durand', prenom: 'Zoé', consentement: true })
    expect(wrapper.find('[data-test="transfert-actif"]').text()).toContain('3 janvier 2027')
  })
})
