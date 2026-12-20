import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { anneeSuivante, proposerCode, slugifier } from '@/courses/outils'
import { appliquerLangue } from '@/i18n'
import { choisirFichier, monterApp, simulerFetch } from './aides'

function categorie(id: number, epreuve: string, ordre: number, extra = {}) {
  return {
    id,
    nom: `Cat ${id}`,
    code: `C${id}`,
    epreuve,
    ordre,
    min_equipiers: 3,
    max_equipiers: 5,
    min_age: null,
    max_age: null,
    sexe: '',
    patins: 'indifferent',
    description: '',
    aucun_membre_eligible: false,
    ...extra,
  }
}

const COURSE = {
  nom: 'Roller 2027',
  uid: 'roller-2027',
  organisateur: 'Rollers',
  ville: 'Lyon',
  pays: 'FR',
  url: 'https://exemple.org',
  url_inscription: '',
  description: '',
  lien_organisation: 'officiel',
  date_course: '2027-06-12',
  date_fermeture_inscriptions: '2027-05-01',
  date_age: null,
  logo: null,
  active: false,
  publiee: false,
  periode: 'ouverte',
  visible: false,
  dupliquee_de: null,
  etat_affiche: 'en_attente_activation',
  categories: [
    categorie(1, '24h', 0),
    categorie(2, '6h', 1),
    categorie(3, '24h', 2, { max_age: 17, aucun_membre_eligible: true }),
    categorie(4, '', 3),
  ],
}

describe('outils', () => {
  it('propose l annee suivante', () => {
    expect(anneeSuivante('24h-du-mans-2027')).toBe('24h-du-mans-2028')
    expect(anneeSuivante('24h du Mans 2027')).toBe('24h du Mans 2028')
    expect(anneeSuivante('6h de Paris')).toBe('6h de Paris')
    expect(anneeSuivante('course-12027')).toBe('course-12027')
  })

  it('slugifie et propose un code', () => {
    expect(slugifier('Les 24 Heures du Mans — édition 2027 !')).toBe(
      'les-24-heures-du-mans-edition-2027',
    )
    expect(proposerCode('Prestige mixte', [])).toBe('PM')
    expect(proposerCode('Vétéran', [])).toBe('VET')
    expect(proposerCode('Prestige mixte', ['PM', 'pm2'])).toBe('PM3')
  })
})

describe('création et duplication', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('preremplit nom et identifiant avec l annee suivante', async () => {
    const appels = simulerFetch({
      'GET /api/v1/mes-courses': [{ status: 200, body: [COURSE] }],
      'GET /api/v1/courses/modeles': [{ status: 200, body: [] }],
      'POST /api/v1/courses/roller-2027/dupliquer': [
        {
          status: 422,
          body: { detail: [{ loc: ['body', 'date_course'], msg: 'Date passée', type: 'x' }] },
        },
      ],
    })
    const { wrapper } = await monterApp('/mes-courses/nouvelle?source=roller-2027')
    await flushPromises()
    expect((wrapper.find('[data-test="nom"]').element as HTMLInputElement).value).toBe(
      'Roller 2028',
    )
    expect((wrapper.find('[data-test="uid"]').element as HTMLInputElement).value).toBe(
      'roller-2028',
    )
    expect(wrapper.find('#organisateur').exists()).toBe(false) // duplication : champs reduits
    await wrapper.find('[data-test="date_course"]').setValue('2020-01-01')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const appel = appels.find((a) => a.cle === 'POST /api/v1/courses/roller-2027/dupliquer')!
    expect(appel.corps).toMatchObject({ nom: 'Roller 2028', uid: 'roller-2028', date_age: null })
    expect(wrapper.text()).toContain('Date passée')
  })

  it('propose l identifiant a partir du nom pour une course vierge', async () => {
    simulerFetch({
      'GET /api/v1/mes-courses': [{ status: 200, body: [] }],
      'GET /api/v1/courses/modeles': [{ status: 200, body: [] }],
    })
    const { wrapper } = await monterApp('/mes-courses/nouvelle')
    await flushPromises()
    await wrapper.find('[data-test="nom"]').setValue('6h de Paris 2027')
    expect((wrapper.find('[data-test="uid"]').element as HTMLInputElement).value).toBe(
      '6h-de-paris-2027',
    )
  })
})

describe('logo à la création', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  function reponses(logo: { status: number; body: unknown }) {
    return simulerFetch({
      'GET /api/v1/mes-courses': [{ status: 200, body: [] }],
      'GET /api/v1/courses/modeles': [{ status: 200, body: [] }],
      'POST /api/v1/courses': [{ status: 201, body: COURSE }],
      'POST /api/v1/courses/roller-2027/logo': [logo],
      'GET /api/v1/courses/roller-2027/gestion': [{ status: 200, body: COURSE }],
      'GET /api/v1/courses/roller-2027/alias': [{ status: 200, body: [] }],
    })
  }

  it('envoie le logo choisi juste apres la creation', async () => {
    const appels = reponses({ status: 200, body: COURSE })
    const { wrapper, routeur } = await monterApp('/mes-courses/nouvelle')
    await flushPromises()
    await choisirFichier(wrapper.find('[data-test="champ-logo"] [data-test="fichier-image"]'))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const envoi = appels.find((a) => a.cle === 'POST /api/v1/courses/roller-2027/logo')!
    expect((envoi.corps as Record<string, unknown>).fichier).toMatchObject({ type: 'image/jpeg' })
    await vi.waitFor(() => expect(routeur.currentRoute.value.path).toBe('/mes-courses/roller-2027'))
  })

  it('logo refuse : la course est creee et l erreur montree sur la page de gestion', async () => {
    reponses({
      status: 422,
      body: { detail: [{ loc: ['body', 'fichier'], msg: 'Format refusé', type: 'x' }] },
    })
    const { wrapper, routeur } = await monterApp('/mes-courses/nouvelle')
    await flushPromises()
    await choisirFichier(wrapper.find('[data-test="fichier-image"]'))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    await vi.waitFor(() => expect(routeur.currentRoute.value.path).toBe('/mes-courses/roller-2027'))
    await vi.waitFor(() => expect(wrapper.text()).toContain('Format refusé'))
  })

  it('sans logo choisi : aucun envoi', async () => {
    const appels = reponses({ status: 200, body: COURSE })
    const { wrapper } = await monterApp('/mes-courses/nouvelle')
    await flushPromises()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(appels.some((a) => a.cle.endsWith('/logo'))).toBe(false)
  })
})

describe('création depuis un modèle (fiche 8.3)', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('reprend la description du modele et envoie depuis_modele', async () => {
    const appels = simulerFetch({
      'GET /api/v1/mes-courses': [{ status: 200, body: [] }],
      'GET /api/v1/courses/modeles': [
        {
          status: 200,
          body: [
            {
              uid: 'modele-24h',
              nom: '24h en équipe',
              description: 'Course de 24 heures',
              ville: 'Le Mans',
              pays: 'FR',
              epreuves: ['24h'],
              nb_categories: 7,
            },
          ],
        },
      ],
      'POST /api/v1/courses': [{ status: 422, body: { detail: [] } }],
    })
    const { wrapper } = await monterApp('/mes-courses/nouvelle')
    await flushPromises()
    await wrapper.find('[data-test="depart-modele"] input').setValue(true)
    expect(wrapper.find('[data-test="modele-modele-24h"]').text()).toContain('7 catégories')
    await wrapper.find('[data-test="modele-modele-24h"] input').setValue(true)
    await flushPromises()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const appel = appels.find((a) => a.cle === 'POST /api/v1/courses')!
    expect(appel.corps).toMatchObject({
      depuis_modele: 'modele-24h',
      description: 'Course de 24 heures',
      organisateur: '',
    })
  })
})

describe('éditeur de catégories', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  async function monter(reponses = {}) {
    const appels = simulerFetch({
      'GET /api/v1/courses/roller-2027/gestion': [{ status: 200, body: COURSE }],
      ...reponses,
    })
    const { wrapper } = await monterApp('/mes-courses/roller-2027/categories')
    await flushPromises()
    return { wrapper, appels }
  }

  it('regroupe par epreuve et avertit pour un age maximum inferieur a 18 ans', async () => {
    const { wrapper } = await monter()
    const groupes = wrapper.findAll('[data-test="groupe"]')
    expect(groupes.map((g) => g.find('h2').text())).toEqual(['24h', '6h', 'Sans épreuve'])
    expect(groupes[0]!.findAll('[data-test="categorie"] strong').map((s) => s.text())).toEqual([
      'Cat 1',
      'Cat 3',
    ])
    const avertissements = wrapper.findAll('[data-test="avertissement"]')
    expect(avertissements).toHaveLength(1)
    expect(avertissements[0]!.text()).toContain('Aucun membre ne peut être éligible')
  })

  it('reordonne dans une epreuve avec les fleches', async () => {
    const { wrapper, appels } = await monter({
      'POST /api/v1/courses/roller-2027/categories/ordre': [
        {
          status: 200,
          body: [
            categorie(3, '24h', 0),
            categorie(1, '24h', 1),
            categorie(2, '6h', 2),
            categorie(4, '', 3),
          ],
        },
      ],
    })
    const premierGroupe = wrapper.findAll('[data-test="groupe"]')[0]!
    await premierGroupe.findAll('[data-test="monter"]')[1]!.trigger('click')
    await flushPromises()
    const appel = appels.find((a) => a.cle.endsWith('/categories/ordre'))!
    expect(appel.corps).toEqual({ ids: [3, 1, 2, 4] })
    expect(
      wrapper
        .findAll('[data-test="groupe"]')[0]!
        .findAll('[data-test="categorie"] strong')
        .map((s) => s.text()),
    ).toEqual(['Cat 3', 'Cat 1'])
  })

  it('reordonne par glisser-deposer', async () => {
    const { wrapper, appels } = await monter({
      'POST /api/v1/courses/roller-2027/categories/ordre': [
        { status: 200, body: COURSE.categories },
      ],
    })
    const elements = wrapper.findAll('[data-test="groupe"]')[0]!.findAll('[data-test="categorie"]')
    await elements[1]!.trigger('dragstart')
    await elements[0]!.trigger('drop')
    await flushPromises()
    expect(appels.find((a) => a.cle.endsWith('/categories/ordre'))!.corps).toEqual({
      ids: [3, 1, 2, 4],
    })
  })
})
