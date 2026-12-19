/**
 * Client minimal de l'API headless d'allauth (client « browser » : session + cookie CSRF).
 * Documentation : https://docs.allauth.org/en/latest/headless/openapi-specification/
 */
import { lireConfig } from '@/config'
import { langueCourante } from '@/i18n'
import { lireCookie } from './client'

const BASE = '/_allauth/browser/v1'

export interface Flux {
  id: string
  is_pending?: boolean
}

export interface ErreurAllauth {
  message: string
  code: string
  param?: string
}

export interface ReponseAllauth {
  status: number
  data?: {
    user?: { id: number; email: string }
    flows?: Flux[]
  }
  meta?: { is_authenticated?: boolean }
  errors?: ErreurAllauth[]
}

export async function appelAllauth(
  methode: 'GET' | 'POST' | 'DELETE' | 'PUT',
  chemin: string,
  corps?: Record<string, unknown>,
): Promise<ReponseAllauth> {
  const entetes: Record<string, string> = {
    Accept: 'application/json',
    'Accept-Language': langueCourante(),
  }
  if (methode !== 'GET') {
    const jeton = lireCookie(lireConfig().csrfCookieName)
    if (jeton) entetes['X-CSRFToken'] = jeton
  }
  if (corps) entetes['Content-Type'] = 'application/json'
  const reponse = await fetch(`${BASE}${chemin}`, {
    method: methode,
    headers: entetes,
    credentials: 'same-origin',
    body: corps ? JSON.stringify(corps) : undefined,
  })
  try {
    return (await reponse.json()) as ReponseAllauth
  } catch {
    return { status: reponse.status }
  }
}

/** Erreurs d'allauth regroupees par champ ('__all__' pour les erreurs generales). */
export function erreursAllauth(reponse: ReponseAllauth): Record<string, string> {
  const resultat: Record<string, string> = {}
  for (const erreur of reponse.errors ?? []) {
    resultat[erreur.param ?? '__all__'] ??= erreur.message
  }
  return resultat
}
