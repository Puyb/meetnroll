import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue, langueInitiale } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

describe('App', () => {
  beforeEach(() => {
    localStorage.clear()
    appliquerLangue('fr')
    simulerFetch({ 'GET /api/v1/courses': [{ status: 200, body: [] }] })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('affiche l en-tete, la page et le pied de page', async () => {
    const { wrapper } = await monterApp('/')
    await flushPromises()
    expect(wrapper.text()).toContain('Meet and Roll')
    expect(wrapper.find('[data-test="propose-par"]').text()).toBe('Proposé par les 24h Rollers')
    const liens = wrapper.findAll('.mnr-liens-legaux a').map((a) => a.attributes('href'))
    expect(liens).toEqual(['/confidentialite', '/cgu', '/mentions-legales'])
  })

  it('change de langue sans rechargement et la retient', async () => {
    const { wrapper } = await monterApp('/')
    await flushPromises()
    const selecteur = () => wrapper.find('[data-test="selecteur-langue"]')
    const proposees = () =>
      selecteur()
        .findAll('button')
        .map((b) => b.attributes('data-langue'))
    // Drapeaux des autres langues seulement
    expect(proposees()).toEqual(['en', 'de', 'it'])
    expect(selecteur().find('[data-langue="en"] img').attributes('alt')).toBe('English')
    await selecteur().find('[data-langue="en"]').trigger('click')
    await flushPromises()
    expect(proposees()).toEqual(['fr', 'de', 'it'])
    expect(wrapper.find('[data-test="propose-par"]').text()).toBe('Brought to you by 24h Rollers')
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem('mnr_langue')).toBe('en')
    expect(langueInitiale()).toBe('en')
  })

  it('affiche la page introuvable pour une route inconnue', async () => {
    const { wrapper } = await monterApp('/cette/page/nexiste/pas')
    await flushPromises()
    expect(wrapper.find('[data-test="page-introuvable"]').exists()).toBe(true)
  })
})

describe('pages légales', () => {
  beforeEach(() => appliquerLangue('fr'))

  it('rend le Markdown sans HTML brut, en FR et en EN', async () => {
    const { wrapper } = await monterApp('/confidentialite')
    await flushPromises()
    const page = wrapper.find('[data-test="page-legale"]')
    expect(page.find('h1').text()).toBe('Politique de confidentialité')
    expect(page.text()).toContain('jamais affichée')
    expect(page.text()).toContain('Dernière mise à jour')
    appliquerLangue('en')
    await flushPromises()
    expect(wrapper.find('[data-test="page-legale"] h1').text()).toBe('Privacy policy')
  })
})
