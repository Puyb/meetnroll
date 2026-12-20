/**
 * Drapeaux des langues (Q31), du paquet flag-icons (MIT). Importes un a un pour n'embarquer que
 * ceux des langues proposees (settings.LANGUES_PROPOSEES) : Royaume-Uni pour l'anglais, Ligue
 * arabe pour l'arabe, Catalogne et Pays basque pour le catalan et le basque.
 */
import drapeauFr from 'flag-icons/flags/4x3/fr.svg'
import drapeauEn from 'flag-icons/flags/4x3/gb.svg'
import drapeauDe from 'flag-icons/flags/4x3/de.svg'
import drapeauIt from 'flag-icons/flags/4x3/it.svg'
import drapeauNl from 'flag-icons/flags/4x3/nl.svg'
import drapeauEs from 'flag-icons/flags/4x3/es.svg'
import drapeauPt from 'flag-icons/flags/4x3/pt.svg'
import drapeauAr from 'flag-icons/flags/4x3/arab.svg'
import drapeauCa from 'flag-icons/flags/4x3/es-ct.svg'
import drapeauCs from 'flag-icons/flags/4x3/cz.svg'
import drapeauDa from 'flag-icons/flags/4x3/dk.svg'
import drapeauEl from 'flag-icons/flags/4x3/gr.svg'
import drapeauEu from 'flag-icons/flags/4x3/es-pv.svg'
import drapeauFi from 'flag-icons/flags/4x3/fi.svg'
import drapeauHr from 'flag-icons/flags/4x3/hr.svg'
import drapeauHu from 'flag-icons/flags/4x3/hu.svg'
import drapeauJa from 'flag-icons/flags/4x3/jp.svg'
import drapeauKo from 'flag-icons/flags/4x3/kr.svg'
import drapeauLb from 'flag-icons/flags/4x3/lu.svg'
import drapeauNo from 'flag-icons/flags/4x3/no.svg'
import drapeauPl from 'flag-icons/flags/4x3/pl.svg'
import drapeauRo from 'flag-icons/flags/4x3/ro.svg'
import drapeauRu from 'flag-icons/flags/4x3/ru.svg'
import drapeauSk from 'flag-icons/flags/4x3/sk.svg'
import drapeauSl from 'flag-icons/flags/4x3/si.svg'
import drapeauSr from 'flag-icons/flags/4x3/rs.svg'
import drapeauSv from 'flag-icons/flags/4x3/se.svg'
import drapeauTr from 'flag-icons/flags/4x3/tr.svg'
import drapeauUk from 'flag-icons/flags/4x3/ua.svg'
import drapeauZh from 'flag-icons/flags/4x3/cn.svg'

const DRAPEAUX: Record<string, string> = {
  fr: drapeauFr,
  en: drapeauEn,
  de: drapeauDe,
  it: drapeauIt,
  nl: drapeauNl,
  es: drapeauEs,
  pt: drapeauPt,
  ar: drapeauAr,
  ca: drapeauCa,
  cs: drapeauCs,
  da: drapeauDa,
  el: drapeauEl,
  eu: drapeauEu,
  fi: drapeauFi,
  hr: drapeauHr,
  hu: drapeauHu,
  ja: drapeauJa,
  ko: drapeauKo,
  lb: drapeauLb,
  no: drapeauNo,
  pl: drapeauPl,
  ro: drapeauRo,
  ru: drapeauRu,
  sk: drapeauSk,
  sl: drapeauSl,
  sr: drapeauSr,
  sv: drapeauSv,
  tr: drapeauTr,
  uk: drapeauUk,
  zh: drapeauZh,
}

/** Adresse de l'image du drapeau d'une langue, ou null si elle n'en a pas. */
export function drapeau(langue: string): string | null {
  return DRAPEAUX[langue] ?? null
}
