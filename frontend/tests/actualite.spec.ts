import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

const ETAT = {
  action: 'desactiver',
  type: 'equipier',
  annonce_id: 3,
  course_uid: 'roller',
  course_nom: 'Roller 6h',
  statut: 'active',
  publique: true,
  inscriptions_ouvertes: true,
}

describe('lien toujours d actualite', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('ne fait rien sans clic, puis execute par POST', async () => {
    const appels = simulerFetch({
      'GET /api/v1/annonces/actualite': [{ status: 200, body: ETAT }],
      'POST /api/v1/annonces/actualite': [{ status: 200, body: { ...ETAT, statut: 'desactivee' } }],
    })
    const { wrapper } = await monterApp('/annonces/actualite/abc')
    await flushPromises()
    expect(wrapper.find('[data-test="question"]').text()).toBe(
      'Désactiver votre annonce pour Roller 6h ?',
    )
    expect(appels.filter((a) => a.cle.startsWith('POST'))).toHaveLength(0)
    await wrapper.find('[data-test="executer"]').trigger('click')
    await flushPromises()
    expect(appels.find((a) => a.cle.startsWith('POST'))!.corps).toEqual({ jeton: 'abc' })
    expect(wrapper.find('[data-test="fait"]').text()).toContain('désactivée')
  })

  it('lien invalide', async () => {
    simulerFetch({
      'GET /api/v1/annonces/actualite': [
        { status: 400, body: { detail: 'x', code: 'jeton_invalide' } },
      ],
    })
    const { wrapper } = await monterApp('/annonces/actualite/abc')
    await flushPromises()
    expect(wrapper.find('[data-test="erreur"]').text()).toContain("n'est plus valable")
  })
})
