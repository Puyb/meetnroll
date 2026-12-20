import { createI18n } from 'vue-i18n'
import de from './de.json'
import en from './en.json'
import fr from './fr.json'
import it from './it.json'

/** FR et EN au MVP, DE et IT ensuite (fiche 8.2). */
export const LANGUES = ['fr', 'en', 'de', 'it'] as const
export type Langue = (typeof LANGUES)[number]

const CLE_STOCKAGE = 'mnr_langue'

function estLangue(valeur: unknown): valeur is Langue {
  return typeof valeur === 'string' && (LANGUES as readonly string[]).includes(valeur)
}

/** Nom d'une langue dans cette langue (« Deutsch »), pour le selecteur. */
export function nomNatif(langue: Langue): string {
  try {
    const nom = new Intl.DisplayNames([langue], { type: 'language' }).of(langue) ?? langue
    return nom.charAt(0).toLocaleUpperCase(langue) + nom.slice(1)
  } catch {
    return langue
  }
}

/**
 * Langue demandee par le lien (?lang=, hreflang), sinon enregistree, sinon celle du navigateur
 * si elle est geree, sinon le francais.
 */
export function langueInitiale(): Langue {
  try {
    const demandee = new URLSearchParams(window.location.search).get('lang')
    if (estLangue(demandee)) {
      localStorage.setItem(CLE_STOCKAGE, demandee)
      return demandee
    }
  } catch {
    // adresse ou stockage indisponible : on ignore
  }
  try {
    const enregistree = localStorage.getItem(CLE_STOCKAGE)
    if (estLangue(enregistree)) return enregistree
  } catch {
    // stockage indisponible (navigation privee, apercu...) : on ignore
  }
  const navigateur = (navigator.language || '').slice(0, 2).toLowerCase()
  return estLangue(navigateur) ? navigateur : 'fr'
}

export const i18n = createI18n({
  legacy: false,
  locale: langueInitiale(),
  // Cle absente en allemand ou en italien : anglais (avertissement en developpement)
  fallbackLocale: { de: ['en', 'fr'], it: ['en', 'fr'], default: ['fr'] },
  messages: { fr, en, de, it },
})

type Ecouteur = (langue: Langue) => void | Promise<void>
const ecouteurs: Ecouteur[] = []

/** Permet a d'autres modules (compte, 0.2) de reagir a un changement de langue. */
export function surChangementLangue(ecouteur: Ecouteur): void {
  ecouteurs.push(ecouteur)
}

export function langueCourante(): Langue {
  return i18n.global.locale.value as Langue
}

export function appliquerLangue(langue: Langue): void {
  i18n.global.locale.value = langue
  document.documentElement.lang = langue
}

export async function changerLangue(langue: Langue): Promise<void> {
  appliquerLangue(langue)
  try {
    localStorage.setItem(CLE_STOCKAGE, langue)
  } catch {
    // stockage indisponible : la langue ne sera pas retenue d'une visite a l'autre
  }
  await Promise.all(ecouteurs.map((ecouteur) => ecouteur(langue)))
}
