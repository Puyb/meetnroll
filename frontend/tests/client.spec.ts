import { afterEach, describe, expect, it } from 'vitest'
import { entetesCommuns, erreursDeChamps, lireCookie } from '@/api/client'
import { appliquerLangue } from '@/i18n'

function configurer(nomCookie: string) {
  document.body.innerHTML = `<script id="mnr-config" type="application/json">${JSON.stringify({
    csrfCookieName: nomCookie,
    langue: 'fr',
  })}</script>`
}

async function passer(methode: string) {
  const request = new Request('http://localhost/api/v1/sante', { method: methode })
  const onRequest = entetesCommuns.onRequest as (o: { request: Request }) => Promise<Request>
  return onRequest({ request })
}

describe('client API', () => {
  afterEach(() => {
    document.cookie = '__Host-mnr_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
    document.cookie = 'mnr_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
  })

  it('lit le nom du cookie CSRF dans la configuration injectee', async () => {
    configurer('mnr_csrf')
    document.cookie = 'mnr_csrf=jeton123'
    expect(lireCookie('mnr_csrf')).toBe('jeton123')
    const requete = await passer('POST')
    expect(requete.headers.get('X-CSRFToken')).toBe('jeton123')
  })

  it("n'ajoute pas le jeton aux lectures", async () => {
    configurer('mnr_csrf')
    document.cookie = 'mnr_csrf=jeton123'
    const requete = await passer('GET')
    expect(requete.headers.get('X-CSRFToken')).toBeNull()
  })

  it('envoie la langue courante', async () => {
    configurer('mnr_csrf')
    appliquerLangue('en')
    const requete = await passer('GET')
    expect(requete.headers.get('Accept-Language')).toBe('en')
    appliquerLangue('fr')
  })

  it('traduit les erreurs 422 en messages par champ', () => {
    const erreur = {
      detail: [
        { loc: ['body', 'nom'], msg: 'Nom deja pris', type: 'value_error' },
        { loc: ['body', 'nom'], msg: 'Second message', type: 'value_error' },
        { loc: ['body', 'date'], msg: 'Date invalide', type: 'value_error' },
      ],
    }
    expect(erreursDeChamps(erreur)).toEqual({ nom: 'Nom deja pris', date: 'Date invalide' })
    expect(erreursDeChamps({ detail: 'Non connecté' })).toEqual({})
    expect(erreursDeChamps(null)).toEqual({})
  })
})
