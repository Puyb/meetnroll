/** Actions proposees dans « Mes annonces » selon le statut (matrice de la fiche 2.7). */
export type Action =
  | 'modifier'
  | 'publier'
  | 'rendre-privee'
  | 'desactiver'
  | 'reactiver'
  | 'pourvue'
  | 'rouvrir'
  | 'supprimer'

export function actionsDisponibles(
  statut: string,
  publique: boolean,
  inscriptionsOuvertes: boolean,
): Action[] {
  switch (statut) {
    case 'active':
      return [
        'modifier',
        publique ? 'rendre-privee' : 'publier',
        'desactiver',
        'pourvue',
        'supprimer',
      ]
    case 'desactivee':
      return [...(inscriptionsOuvertes ? (['reactiver'] as Action[]) : []), 'modifier', 'supprimer']
    case 'pourvue':
      return [...(inscriptionsOuvertes ? (['rouvrir'] as Action[]) : []), 'supprimer']
    default: // expiree, suspendue
      return ['supprimer']
  }
}

/** Actions qui demandent une confirmation. */
export const A_CONFIRMER: Action[] = ['supprimer', 'pourvue', 'rouvrir']
