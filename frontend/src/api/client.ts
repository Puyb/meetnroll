import createClient, { type Middleware } from 'openapi-fetch'
import { lireConfig } from '@/config'
import { langueCourante } from '@/i18n'
import type { paths } from './schema'

const METHODES_MODIFIANTES = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export function lireCookie(nom: string): string | null {
  for (const morceau of document.cookie ? document.cookie.split('; ') : []) {
    const separateur = morceau.indexOf('=')
    if (morceau.slice(0, separateur) === nom) {
      return decodeURIComponent(morceau.slice(separateur + 1))
    }
  }
  return null
}

/** Ajoute le jeton CSRF aux requetes modifiantes et la langue courante a toutes. */
export const entetesCommuns: Middleware = {
  onRequest({ request }) {
    request.headers.set('Accept-Language', langueCourante())
    if (METHODES_MODIFIANTES.has(request.method.toUpperCase())) {
      const jeton = lireCookie(lireConfig().csrfCookieName)
      if (jeton) request.headers.set('X-CSRFToken', jeton)
    }
    return request
  },
}

// Les chemins du schema contiennent deja le prefixe /api/v1. URL absolue : `new Request()`
// refuse les URL relatives hors navigateur (tests).
export const api = createClient<paths>({
  baseUrl: typeof window === 'undefined' ? '' : window.location.origin,
  credentials: 'same-origin',
  // fetch resolu a chaque appel (et non capture a la creation) : remplacable dans les tests.
  fetch: (requete) => globalThis.fetch(requete),
})
api.use(entetesCommuns)

interface ErreurValidation {
  loc: (string | number)[]
  msg: string
}

/**
 * Traduit une erreur 422 de l'API ({"detail": [{"loc": ["body", "champ"], "msg": ...}]})
 * en messages par champ, pour les afficher sous les champs d'un formulaire.
 */
export function erreursDeChamps(erreur: unknown): Record<string, string> {
  const resultat: Record<string, string> = {}
  const detail = (erreur as { detail?: unknown } | null)?.detail
  if (!Array.isArray(detail)) return resultat
  for (const element of detail as ErreurValidation[]) {
    const loc = element.loc ?? []
    const champ = String(loc[loc.length - 1] ?? '__all__')
    resultat[champ] ??= element.msg
  }
  return resultat
}
