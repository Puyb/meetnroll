<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { nomLangue } from '@/annonces/affichage'

/** « Ils cherchent une equipe » (fiche 6.1) : agregats par categorie, regroupes par epreuve. */
type Compteur = components['schemas']['CompteurGroupeOut']

const props = defineProps<{ uid: string }>()
const { t, locale } = useI18n()
const compteurs = ref<Compteur[]>([])

onMounted(async () => {
  const { data } = await api.GET('/api/v1/courses/{uid}/groupes', {
    params: { path: { uid: props.uid } },
  })
  compteurs.value = data ?? []
})

const epreuves = computed(() => {
  const groupes = new Map<string, Compteur[]>()
  for (const c of compteurs.value) {
    const liste = groupes.get(c.categorie.epreuve) ?? []
    liste.push(c)
    groupes.set(c.categorie.epreuve, liste)
  }
  return [...groupes.entries()].map(([nom, lignes]) => ({ nom, lignes }))
})

/** Gentile quand il existe (« francophones »), sinon « parlant néerlandais ». */
const gentiles = computed<Record<string, string>>(() => ({
  fr: t('groupes.locuteurs.fr'),
  en: t('groupes.locuteurs.en'),
  de: t('groupes.locuteurs.de'),
  it: t('groupes.locuteurs.it'),
  es: t('groupes.locuteurs.es'),
  pt: t('groupes.locuteurs.pt'),
}))

function dont(c: Compteur) {
  if (!c.langue_principale) return ''
  const qui =
    gentiles.value[c.langue_principale] ??
    t('groupes.parlant', { langue: nomLangue(c.langue_principale, locale.value).toLowerCase() })
  return t('groupes.dont', { n: c.nb_langue_principale, qui })
}
</script>

<template>
  <section v-if="compteurs.length" class="mnr-groupes" data-test="groupes">
    <h2>{{ t('groupes.titre') }}</h2>
    <div v-for="e in epreuves" :key="e.nom">
      <h3 v-if="e.nom">{{ e.nom }}</h3>
      <ul>
        <li v-for="c in e.lignes" :key="c.categorie.id" data-test="groupe">
          <RouterLink :to="`/courses/${uid}/equipiers?categorie=${c.categorie.id}`">
            {{
              t('groupes.ligne', { n: c.nb_equipiers, categorie: c.categorie.nom }, c.nb_equipiers)
            }}
          </RouterLink>
          {{ dont(c) }}
        </li>
      </ul>
    </div>
    <slot />
  </section>
</template>

<style scoped>
.mnr-groupes ul {
  padding-left: 20px;
  margin: 4px 0 12px;
}
.mnr-groupes li {
  margin: 4px 0;
}
.mnr-groupes h3 {
  font-size: 1rem;
  margin: 8px 0 0;
}
</style>
