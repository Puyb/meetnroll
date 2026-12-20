import type { Traduire } from '@/courses/format'

/** Libelle traduit d'un code de refus de la messagerie (fiche 3.1). */
export function libelleCode(code: string | null | undefined, t: Traduire): string {
  const libelles: Record<string, string> = {
    plus_de_place: t('messagerie.code.plus_de_place'),
    annonce_close: t('messagerie.code.annonce_close'),
    annonce_equipe_requise: t('messagerie.code.annonce_equipe_requise'),
    annonce_suspendue: t('messagerie.code.annonce_suspendue'),
    conversation_lecture_seule: t('messagerie.code.lecture_seule'),
    conversation_refusee: t('messagerie.code.refusee'),
    conversation_close: t('messagerie.code.close'),
    bloque: t('messagerie.code.bloque'),
    compte_banni: t('messagerie.code.impossible'),
    limite_atteinte: t('messagerie.code.limite'),
    corps_vide: t('messagerie.code.corps_vide'),
  }
  return (code && libelles[code]) || t('messagerie.code.impossible')
}

export type Segment = { texte: string; lien?: string }

/** Decoupe un texte brut en segments, les URL devenant des liens (jamais de v-html). */
export function segments(texte: string): Segment[] {
  const resultat: Segment[] = []
  const motif = /https?:\/\/[^\s<>"]+[^\s<>".,;:!?)\]]/g
  let debut = 0
  for (const trouve of texte.matchAll(motif)) {
    if (trouve.index > debut) resultat.push({ texte: texte.slice(debut, trouve.index) })
    resultat.push({ texte: trouve[0], lien: trouve[0] })
    debut = trouve.index + trouve[0].length
  }
  if (debut < texte.length) resultat.push({ texte: texte.slice(debut) })
  return resultat
}

/** Date relative courte (« il y a 5 min », « hier »...). */
export function dateRelative(iso: string, langue: string, maintenant = Date.now()): string {
  const ecart = (new Date(iso).getTime() - maintenant) / 1000
  const format = new Intl.RelativeTimeFormat(langue, { numeric: 'auto' })
  const unites: [Intl.RelativeTimeFormatUnit, number][] = [
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ]
  for (const [unite, secondes] of unites) {
    if (Math.abs(ecart) >= secondes) return format.format(Math.round(ecart / secondes), unite)
  }
  return format.format(0, 'minute')
}
