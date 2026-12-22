import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { filtresDepuisQuery, filtresVides, queryDepuisFiltres } from '@/annonces/filtres'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'
import { REFERENTIELS } from './profils.spec'

describe('filtres et query string', () => {
  it('aller-retour sans perte', () => {
    const filtres = {
      ...filtresVides(),
      categorie: [3, 5],
      langue: ['fr'],
      niveau: ['confirme', 'competition'],
      q: ' equipe ',
      page: 2,
    }
    const query = queryDepuisFiltres(filtres)
    expect(query).toEqual({
      categorie: ['3', '5'],
      langue: ['fr'],
      niveau: ['confirme', 'competition'],
      q: 'equipe',
      page: '2',
    })
    expect(filtresDepuisQuery(query as never)).toEqual({ ...filtres, q: 'equipe' })
  })

  it('valeur unique, valeurs invalides et parametres d age ignores', () => {
    const filtres = filtresDepuisQuery({
      niveau: 'debutant',
      categorie: ['x', '4'],
      page: '-1',
      age: '40',
    })
    expect(filtres.niveau).toEqual(['debutant'])
    expect(filtres.categorie).toEqual([4])
    expect(filtres.page).toBe(1)
    expect(filtres).not.toHaveProperty('age')
    expect(queryDepuisFiltres(filtresVides())).toEqual({})
  })
})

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

const ANNONCE = {
  id: 9,
  course_uid: 'roller',
  categories: [],
  categories_possibles: [],
  objectif: 'fun',
  participations_course: '',
  meilleur_temps: '',
  message: 'Motivée !',
  publiee_le: null,
  profil: {
    id: 1,
    pseudo: 'Zoé',
    sexe: 'F',
    langues: ['fr', 'en', 'xx'],
    pratiques: ['endurance'],
    niveau: 'confirme',
    patins: 'quad',
    club: '',
    experience_endurance: '',
    courses_passees: '',
    presentation: '',
    photo_url: null,
  },
}

describe('liste des équipiers', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('lit les filtres dans l URL et les ecrit au changement', async () => {
    const urls: string[] = []
    const appels = simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/courses/roller/annonces-equipiers': [
        { status: 200, body: { items: [ANNONCE], total: 1, page: 1 } },
      ],
    })
    const espion = globalThis.fetch as unknown as { mock: { calls: [Request][] } }
    const { wrapper, routeur } = await monterApp('/courses/roller/equipiers?niveau=confirme&q=zoe')
    await flushPromises()
    for (const [requete] of espion.mock.calls) urls.push(requete.url)
    const liste = urls.find((u) => u.includes('/annonces-equipiers'))!
    expect(liste).toContain('niveau=confirme')
    expect(liste).toContain('q=zoe')
    expect(wrapper.find('[data-test="carte-equipier"]').text()).toContain('Zoé')
    // Langues en drapeaux (Q31), Royaume-Uni pour l'anglais ; le code si la langue n'a pas de drapeau
    const langues = wrapper.find('[data-test="carte-equipier"] [data-test="drapeaux-langues"]')
    expect(langues.findAll('img').map((i) => i.attributes('alt'))).toEqual(['Français', 'Anglais'])
    expect(langues.find('[data-langue="en"]').attributes('src')).toContain('gb')
    expect(langues.find('abbr[data-langue="xx"]').text()).toBe('XX')
    expect(wrapper.find('[data-test="total"]').text()).toBe('1 équipier')
    expect((wrapper.find('[data-test="filtre-q"]').element as HTMLInputElement).value).toBe('zoe')

    await wrapper.find('[data-test="filtre-q"]').setValue('rapide')
    await wrapper.find('[data-test="filtre-q"]').trigger('change')
    await flushPromises()
    expect(routeur.currentRoute.value.query).toEqual({ niveau: ['confirme'], q: 'rapide' })
    expect(appels.filter((a) => a.cle.endsWith('/annonces-equipiers')).length).toBe(2)
    expect(wrapper.find('[data-test="contacter"]').attributes('href')).toBe(
      '/courses/roller/equipiers/9/contacter',
    )
  })

  it('changement d onglet : la reponse en retard de l autre onglet est ecartee', async () => {
    simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/courses/roller': [{ status: 200, body: COURSE }],
      'GET /api/v1/courses/roller/annonces-equipes': [
        { status: 200, body: { items: [], total: 0, page: 1 } },
      ],
    })
    // La liste des equipiers ne repond qu'a la fin, apres celle des equipes.
    const simule = globalThis.fetch
    let repondre: () => void = () => {}
    const retard = new Promise<void>((r) => (repondre = r))
    vi.stubGlobal('fetch', async (url: string | Request, options?: RequestInit) => {
      const requete = url instanceof Request ? url : new Request(`http://localhost${url}`, options)
      if (requete.url.includes('/annonces-equipiers')) {
        await retard
        return new Response(JSON.stringify({ items: [ANNONCE], total: 1, page: 1 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      return simule(url, options)
    })
    const { wrapper, routeur } = await monterApp('/courses/roller/equipiers')
    await flushPromises()
    await routeur.push('/courses/roller/equipes')
    await flushPromises()
    expect(wrapper.find('[data-test="total"]').text()).toBe('Aucune équipe')
    repondre()
    await flushPromises()
    expect(wrapper.find('[data-test="carte-equipier"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="total"]').text()).toBe('Aucune équipe')
  })
})
