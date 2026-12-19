import type { Router } from 'vue-router'

/** Destination « next » acceptee seulement si c'est un chemin local (pas de redirection externe). */
export function destinationSure(suivant: unknown, defaut = '/'): string {
  if (typeof suivant !== 'string') return defaut
  if (!suivant.startsWith('/') || suivant.startsWith('//') || suivant.startsWith('/\\')) {
    return defaut
  }
  return suivant
}

/** Apres connexion : retour a la page d'origine. L'admin Django n'est pas une route de la SPA. */
export async function allerVers(routeur: Router, suivant: unknown): Promise<void> {
  const destination = destinationSure(suivant)
  if (destination === '/admin' || destination.startsWith('/admin/')) {
    window.location.assign(destination)
    return
  }
  await routeur.push(destination)
}
