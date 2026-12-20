import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import { surChangementLangue } from '@/i18n'
import type { Choix, Referentiels } from '@/profils/types'

/** Listes de choix et libelles (GET /referentiels), recharges au changement de langue. */
export const useReferentielsStore = defineStore('referentiels', () => {
  const donnees = ref<Referentiels | null>(null)
  let enCours: Promise<void> | null = null
  let branche = false

  async function charger(forcer = false): Promise<void> {
    if (donnees.value && !forcer) return
    if (!enCours) {
      enCours = api
        .GET('/api/v1/referentiels')
        .then(({ data }) => {
          if (data) donnees.value = data
        })
        .finally(() => {
          enCours = null
        })
    }
    if (!branche) {
      branche = true
      surChangementLangue(() => void charger(true))
    }
    return enCours
  }

  /** Libelle d'une valeur dans une liste (« niveaux », « pratiques »…). */
  function libelle(
    liste: keyof Omit<Referentiels, 'langues' | 'langues_frequentes'>,
    valeur: string,
  ) {
    const choix = (donnees.value?.[liste] as Choix[] | undefined) ?? []
    return choix.find((c) => c.valeur === valeur)?.libelle ?? valeur
  }

  return { donnees, charger, libelle }
})
