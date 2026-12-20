import type { Traduire } from '@/courses/format'

/** Message d'une reponse 429 (limite de debit) ou 400 captcha_invalide (fiche 4.1). */
export function messageModeration(erreur: unknown, t: Traduire): string | null {
  const e = (erreur ?? {}) as { code?: string; action?: string; limite?: number }
  if (e.code === 'captcha_invalide') return t('moderation.captcha_invalide')
  if (e.code === 'limite_atteinte') {
    return e.action === 'annonce'
      ? t('moderation.limite_annonce', { n: e.limite ?? 3 })
      : t('moderation.limite_conversation', { n: e.limite ?? 10 })
  }
  return null
}
