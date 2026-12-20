/**
 * Configuration injectee par Django dans le gabarit de la SPA (meetnroll/templates/spa.html),
 * sous forme de JSON (`<script id="mnr-config" type="application/json">`).
 * Le nom du cookie CSRF n'est jamais ecrit en dur : il depend de HTTPS (__Host-mnr_csrf / mnr_csrf).
 */
export interface ConfigSpa {
  csrfCookieName: string
  langue: string
  /** Cle de site Turnstile (fiche 4.1) ; vide : pas de captcha (dev, tests). */
  turnstileSitekey: string
}

const DEFAUT: ConfigSpa = { csrfCookieName: 'mnr_csrf', langue: 'fr', turnstileSitekey: '' }

export function lireConfig(): ConfigSpa {
  const element = document.getElementById('mnr-config')
  if (!element?.textContent) return DEFAUT
  try {
    return { ...DEFAUT, ...JSON.parse(element.textContent) }
  } catch {
    return DEFAUT
  }
}
