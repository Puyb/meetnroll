import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appliquerLangue } from '@/i18n'
import { monterApp, simulerFetch } from './aides'

describe('Desinscription des digests', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('ne desinscrit qu apres confirmation', async () => {
    const appels = simulerFetch({
      'POST /api/v1/comptes/desinscription/abc': [{ status: 200, body: { ok: true } }],
    })
    const { wrapper } = await monterApp('/desinscription/abc')
    await flushPromises()
    expect(appels.filter((a) => a.cle.startsWith('POST'))).toHaveLength(0)
    await wrapper.find('[data-test="confirmer-desinscription"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="desinscrit"]').exists()).toBe(true)
  })

  it('signale un lien invalide', async () => {
    simulerFetch({
      'POST /api/v1/comptes/desinscription/faux': [{ status: 400, body: { ok: false } }],
    })
    const { wrapper } = await monterApp('/desinscription/faux')
    await flushPromises()
    await wrapper.find('[data-test="confirmer-desinscription"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="lien-invalide"]').text()).toContain('Lien invalide')
  })
})
