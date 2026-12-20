import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'

/** Badge des messages non lus (en-tete), rafraichi toutes les 60 s quand l'onglet est visible. */
export const useMessagerieStore = defineStore('messagerie', () => {
  const nonLus = ref(0)
  let minuterie: ReturnType<typeof setInterval> | null = null

  async function rafraichir() {
    try {
      const { data } = await api.GET('/api/v1/messagerie/non-lus')
      nonLus.value = data?.total ?? 0
    } catch {
      /* hors ligne : on garde la valeur precedente */
    }
  }

  function demarrer() {
    if (minuterie) return
    void rafraichir()
    minuterie = setInterval(() => {
      if (document.visibilityState === 'visible') void rafraichir()
    }, 60_000)
  }

  function arreter() {
    if (minuterie) clearInterval(minuterie)
    minuterie = null
    nonLus.value = 0
  }

  return { nonLus, rafraichir, demarrer, arreter }
})
