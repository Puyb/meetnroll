import { afterEach, describe, expect, it } from 'vitest'
import { appliquerLangue, i18n, LANGUES, nomNatif } from '@/i18n'

describe('langues (fiche 8.2)', () => {
  afterEach(() => appliquerLangue('fr'))

  it('propose les quatre langues avec leur nom natif', () => {
    expect([...LANGUES]).toEqual(['fr', 'en', 'de', 'it'])
    expect(nomNatif('de')).toBe('Deutsch')
    expect(nomNatif('it')).toBe('Italiano')
  })

  it('traduit en allemand et retombe sur l anglais pour une cle absente', () => {
    appliquerLangue('de')
    expect(document.documentElement.lang).toBe('de')
    expect(i18n.global.t('stats.titre')).not.toBe('Statistiques')
    const cle = 'test_seulement_en'
    i18n.global.mergeLocaleMessage('en', { [cle]: 'English only' })
    expect(i18n.global.t(cle)).toBe('English only')
  })
})
