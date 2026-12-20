/** Aides des ecrans du proprietaire de course (fiche 1.3). */

function sansAccents(texte: string): string {
  return texte.normalize('NFD').replace(/[̀-ͯ]/g, '')
}

/** Identifiant d'URL propose a partir du nom : « 24h du Mans 2027 » -> « 24h-du-mans-2027 ». */
export function slugifier(texte: string): string {
  return sansAccents(texte)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 100)
}

/** Remplace chaque annee (19xx ou 20xx) par l'annee suivante : « roller-2027 » -> « roller-2028 ». */
export function anneeSuivante(texte: string): string {
  return texte.replace(/(?<!\d)(19|20)(\d{2})(?!\d)/g, (annee) => String(Number(annee) + 1))
}

/**
 * Code de categorie propose a partir du nom : initiales en majuscules (« Prestige mixte » -> « PM »),
 * ou les trois premieres lettres d'un nom en un seul mot ; suffixe numerique si deja pris.
 */
export function proposerCode(nom: string, existants: string[]): string {
  const mots = sansAccents(nom)
    .toUpperCase()
    .split(/[^A-Z0-9]+/)
    .filter(Boolean)
  let base =
    mots.length > 1
      ? mots
          .map((m) => m[0])
          .join('')
          .slice(0, 4)
      : (mots[0] ?? '').slice(0, 3)
  if (!base) base = 'CAT'
  const pris = new Set(existants.map((c) => c.toUpperCase()))
  if (!pris.has(base)) return base
  for (let i = 2; ; i++) {
    if (!pris.has(`${base}${i}`)) return `${base}${i}`
  }
}

/** Codes ISO 3166-1 alpha-2 ; les noms sont donnes par Intl.DisplayNames dans la langue courante. */
export const CODES_PAYS =
  'AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(
    ' ',
  )

/** Formulaire de course : chaines, y compris les dates (AAAA-MM-JJ, '' si vide). */
export interface FormulaireCourse {
  nom: string
  uid: string
  organisateur: string
  ville: string
  pays: string
  url: string
  url_inscription: string
  description: string
  lien_organisation: 'officiel' | 'benevole' | 'autre'
  date_course: string
  date_fermeture_inscriptions: string
  date_age: string
}

export function formulaireVide(): FormulaireCourse {
  return {
    nom: '',
    uid: '',
    organisateur: '',
    ville: '',
    pays: 'FR',
    url: '',
    url_inscription: '',
    description: '',
    lien_organisation: 'officiel',
    date_course: '',
    date_fermeture_inscriptions: '',
    date_age: '',
  }
}

export function formulaireDepuis(
  course: Omit<FormulaireCourse, 'date_age'> & { date_age: string | null },
): FormulaireCourse {
  const f = formulaireVide()
  for (const cle of Object.keys(f) as (keyof FormulaireCourse)[]) {
    ;(f as unknown as Record<string, unknown>)[cle] = course[cle] ?? ''
  }
  return f
}

/** Corps envoye a l'API : une date facultative vide devient null. */
export function versApi(f: FormulaireCourse) {
  return { ...f, date_age: f.date_age || null }
}

/** Logo refuse juste apres la creation d'une course : montre une fois par la page de gestion. */
let erreurLogoCreation = ''

export function transmettreErreurLogo(erreur: string) {
  erreurLogoCreation = erreur
}

export function reprendreErreurLogo(): string {
  const erreur = erreurLogoCreation
  erreurLogoCreation = ''
  return erreur
}
