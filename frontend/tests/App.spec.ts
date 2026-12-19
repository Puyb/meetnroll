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
    await wrapper.find('[data-test="selecteur-langue"]').setValue('en')
    await flushPromises()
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
