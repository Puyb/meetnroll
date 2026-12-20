import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const PREFILL = {
  course: { uid: 'roller', nom: 'Roller 24h', visible: true, periode: 'ouverte' },
  nom: 'Les Rapides',
  pays: 'FR',
  email: 'gerant@example.com',
  categorie: 1,
  places: 3,
  composition_h: 2,
  composition_f: 1,
  profils_existants: [],
}

describe('Preremplissage depuis enduroller', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('sans compte : inscription avec e-mail prerempli et retour sur la page', async () => {
    simulerFetch({
      'POST /api/v1/integration/prefill/equipe': [{ status: 200, body: PREFILL }],
      'GET /api/v1/courses/roller': [{ status: 404, body: {} }],
    })
    const { wrapper } = await monterApp('/integration/enduroller/equipe?jeton=abc')
    await flushPromises()
    const lien = wrapper.find('[data-test="creer-compte"]').attributes('href')!
    const url = new URL(lien, 'http://x')
    expect(url.pathname).toBe('/inscription')
    expect(url.searchParams.get('email')).toBe('gerant@example.com')
    expect(url.searchParams.get('next')).toBe('/integration/enduroller/equipe?jeton=abc')
  })

  it('jeton expire : message clair', async () => {
    simulerFetch({
      'POST /api/v1/integration/prefill/equipe': [
        { status: 400, body: { erreur: 'jeton_expire', detail: '' } },
      ],
    })
    const { wrapper } = await monterApp('/integration/enduroller/equipe?jeton=vieux')
    await flushPromises()
    expect(wrapper.find('[data-test="erreur-jeton"]').text()).toContain('Ce lien a expiré')
  })

  it('course fermee : renvoi vers la course', async () => {
    simulerFetch({
      'POST /api/v1/integration/prefill/equipe': [
        { status: 200, body: { ...PREFILL, course: { ...PREFILL.course, periode: 'close' } } },
      ],
      'GET /api/v1/courses/roller': [{ status: 404, body: {} }],
    })
    const { wrapper } = await monterApp('/integration/enduroller/equipe?jeton=abc')
    await flushPromises()
    expect(wrapper.find('[data-test="course-fermee"] a').attributes('href')).toBe('/courses/roller')
  })
})
