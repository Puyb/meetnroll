/** Nom d'une langue dans la langue de l'interface (« it » -> « Italien »). */
export function nomLangue(code: string, langue: string): string {
  try {
    const nom = new Intl.DisplayNames([langue], { type: 'language' }).of(code) ?? code
    return nom.charAt(0).toLocaleUpperCase(langue) + nom.slice(1)
  } catch {
    return code
  }
}

/** Debut d'un texte pour les cartes. */
export function resume(texte: string, longueur = 180): string {
  const propre = texte.replace(/\s+/g, ' ').trim()
  return propre.length <= longueur ? propre : `${propre.slice(0, longueur).trimEnd()}…`
}
