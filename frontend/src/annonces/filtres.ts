import type { LocationQuery, LocationQueryRaw } from 'vue-router'

/** Filtres des listes (fiche 2.5), synchronises avec la query string. Aucun filtre d'age. */
export interface Filtres {
  categorie: number[]
  langue: string[]
  niveau: string[]
  pratique: string[]
  objectif: string[]
  experience: string[]
  participations: string[]
  sexe: string[]
  patins: string[]
  q: string
  page: number
}

const LISTES = [
  'langue',
  'niveau',
  'pratique',
  'objectif',
  'experience',
  'participations',
  'sexe',
  'patins',
] as const

function liste(valeur: LocationQuery[string]): string[] {
  if (valeur === undefined || valeur === null) return []
  return (Array.isArray(valeur) ? valeur : [valeur]).filter((v): v is string => !!v)
}

export function filtresVides(): Filtres {
  return {
    categorie: [],
    langue: [],
    niveau: [],
    pratique: [],
    objectif: [],
    experience: [],
    participations: [],
    sexe: [],
    patins: [],
    q: '',
    page: 1,
  }
}

export function filtresDepuisQuery(query: LocationQuery): Filtres {
  const filtres = filtresVides()
  filtres.categorie = liste(query.categorie)
    .map(Number)
    .filter((n) => Number.isInteger(n) && n > 0)
  for (const cle of LISTES) filtres[cle] = liste(query[cle])
  filtres.q = liste(query.q)[0] ?? ''
  const page = Number(liste(query.page)[0])
  filtres.page = Number.isInteger(page) && page > 1 ? page : 1
  return filtres
}

/** Query string minimale : seuls les filtres renseignes y figurent. */
export function queryDepuisFiltres(filtres: Filtres): LocationQueryRaw {
  const query: LocationQueryRaw = {}
  if (filtres.categorie.length) query.categorie = filtres.categorie.map(String)
  for (const cle of LISTES) if (filtres[cle].length) query[cle] = [...filtres[cle]]
  if (filtres.q.trim()) query.q = filtres.q.trim()
  if (filtres.page > 1) query.page = String(filtres.page)
  return query
}

export function nombreDeFiltres(filtres: Filtres): number {
  return (
    filtres.categorie.length +
    LISTES.reduce((n, cle) => n + filtres[cle].length, 0) +
    (filtres.q.trim() ? 1 : 0)
  )
}
