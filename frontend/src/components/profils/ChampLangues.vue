<script setup lang="ts">
import MultiSelect from 'primevue/multiselect'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useReferentielsStore } from '@/stores/referentiels'

defineProps<{ inputId: string; invalide?: boolean }>()
const langues = defineModel<string[]>({ required: true })
const { t, locale } = useI18n()
const referentiels = useReferentielsStore()

/** Langues frequentes en tete (ordre du serveur), puis les autres par ordre alphabetique. */
const options = computed(() => {
  const codes = referentiels.donnees?.langues ?? []
  const n = referentiels.donnees?.langues_frequentes ?? 0
  let noms: Intl.DisplayNames | null = null
  try {
    noms = new Intl.DisplayNames([locale.value], { type: 'language' })
  } catch {
    noms = null
  }
  const nom = (code: string) => {
    const texte = noms?.of(code) ?? code
    return texte.charAt(0).toLocaleUpperCase(locale.value) + texte.slice(1)
  }
  const frequentes = codes.slice(0, n).map((code) => ({ code, nom: nom(code) }))
  const autres = codes
    .slice(n)
    .map((code) => ({ code, nom: nom(code) }))
    .sort((a, b) => a.nom.localeCompare(b.nom, locale.value))
  return [...frequentes, ...autres]
})
</script>

<template>
  <MultiSelect
    v-model="langues"
    :input-id="inputId"
    :options="options"
    option-label="nom"
    option-value="code"
    filter
    display="chip"
    :placeholder="t('profil.choisir_langues')"
    :invalid="invalide"
    class="mnr-langues"
  />
</template>

<style scoped>
.mnr-langues {
  width: 100%;
}
</style>
