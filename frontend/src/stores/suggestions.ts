import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'

/** Badge « nouvelles » de l'entree Suggestions de « Mon espace » (fiche 5.4). */
export const useSuggestionsStore = defineStore('suggestions', () => {
  const nouvelles = ref(0)

  async function rafraichir() {
    try {
      const { data } = await api.GET('/api/v1/suggestions/nouvelles')
      nouvelles.value = data?.total ?? 0
    } catch {
      /* hors ligne : on garde la valeur precedente */
    }
  }

  return { nouvelles, rafraichir }
})
