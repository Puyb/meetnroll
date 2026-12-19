/** Fonction de traduction (le `t` de vue-i18n). */
export type Traduire = (cle: string, valeurs?: Record<string, unknown>, pluriel?: number) => string

/** Date ISO (AAAA-MM-JJ) affichee selon la langue, sans decalage de fuseau. */
export function formaterDate(iso: string, langue: string): string {
  const [annee, mois, jour] = iso.split('-').map(Number)
  return new Intl.DateTimeFormat(langue, { dateStyle: 'long' }).format(
    new Date(annee!, mois! - 1, jour!),
  )
}

/** Nom du pays dans la langue courante, a partir de son code ISO. */
export function nomPays(code: string, langue: string): string {
  if (!code) return ''
  try {
    return new Intl.DisplayNames([langue], { type: 'region' }).of(code) ?? code
  } catch {
    return code
  }
}

export function lieu(ville: string, pays: string, langue: string): string {
  return [ville, nomPays(pays, langue)].filter(Boolean).join(', ')
}

export interface ReglesCategorie {
  min_equipiers: number
  max_equipiers: number
  min_age?: number | null
  max_age?: number | null
  sexe: string
  patins: string
}

/** Conditions lisibles d'une categorie : « 4 à 10 équipiers », « 40 ans et plus », « Femmes »… */
export function conditionsCategorie(c: ReglesCategorie, t: Traduire): string[] {
  const conditions: string[] = []
  conditions.push(
    c.min_equipiers === c.max_equipiers
      ? t('categorie.equipiers_fixe', { n: c.min_equipiers }, c.min_equipiers)
      : t('categorie.equipiers', { min: c.min_equipiers, max: c.max_equipiers }),
  )
  const minAge = c.min_age ?? null
  const maxAge = c.max_age ?? null
  if (minAge !== null && maxAge !== null) {
    conditions.push(t('categorie.age_entre', { min: minAge, max: maxAge }))
  } else if (minAge !== null) {
    conditions.push(t('categorie.age_min', { n: minAge }))
  } else if (maxAge !== null) {
    conditions.push(t('categorie.age_max', { n: maxAge }))
  }
  if (c.sexe) conditions.push(libelleSexe(c.sexe, t))
  if (c.patins === 'quad') conditions.push(t('categorie.patins_quad'))
  if (c.patins === 'en_ligne') conditions.push(t('categorie.patins_en_ligne'))
  return conditions
}

/** Libelle de la mixite d'une categorie. Cles ecrites en entier : le lint verifie leur existence. */
export function libelleSexe(sexe: string, t: Traduire): string {
  const libelles: Record<string, string> = {
    H: t('categorie.sexe_H'),
    F: t('categorie.sexe_F'),
    HX: t('categorie.sexe_HX'),
    FX: t('categorie.sexe_FX'),
    X: t('categorie.sexe_X'),
  }
  return libelles[sexe] ?? t('categorie.sexe_aucun')
}
