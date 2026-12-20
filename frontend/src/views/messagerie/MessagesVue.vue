<script setup lang="ts">
import Button from 'primevue/button'
import ProgressSpinner from 'primevue/progressspinner'
import Tag from 'primevue/tag'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import { dateRelative } from '@/messagerie/textes'

type Ligne = components['schemas']['ConversationLigne']
type Blocage = components['schemas']['BlocageOut']

const { t, locale } = useI18n()
const onglet = ref<'conversations' | 'archivees' | 'bloques'>('conversations')
const lignes = ref<Ligne[] | null>(null)
const blocages = ref<Blocage[]>([])

async function charger() {
  lignes.value = null
  if (onglet.value === 'bloques') {
    const { data } = await api.GET('/api/v1/messagerie/blocages')
    blocages.value = data ?? []
    lignes.value = []
    return
  }
  const { data } = await api.GET('/api/v1/messagerie/conversations', {
    params: { query: { archivees: onglet.value === 'archivees' } },
  })
  lignes.value = data?.items ?? []
}
onMounted(charger)
watch(onglet, charger)

async function debloquer(blocage: Blocage) {
  if (!window.confirm(t('messagerie.confirmer_deblocage', { nom: blocage.nom }))) return
  await api.DELETE('/api/v1/messagerie/blocages/{id}', { params: { path: { id: blocage.id } } })
  await charger()
}

function badge(ligne: Ligne) {
  if (ligne.en_attente_de_moi) return { texte: t('messagerie.badge.a_vous'), severite: 'warn' }
  if (ligne.statut === 'conclue')
    return { texte: t('messagerie.badge.conclue'), severite: 'success' }
  if (ligne.statut === 'refusee')
    return { texte: t('messagerie.badge.refusee'), severite: 'secondary' }
  if (ligne.lecture_seule)
    return { texte: t('messagerie.badge.lecture_seule'), severite: 'secondary' }
  return null
}
</script>

<template>
  <section>
    <h1>{{ t('messagerie.titre') }}</h1>
    <nav class="mnr-onglets">
      <button
        :class="{ actif: onglet === 'conversations' }"
        data-test="onglet-conversations"
        @click="onglet = 'conversations'"
      >
        {{ t('messagerie.onglet.conversations') }}
      </button>
      <button
        :class="{ actif: onglet === 'archivees' }"
        data-test="onglet-archivees"
        @click="onglet = 'archivees'"
      >
        {{ t('messagerie.onglet.archivees') }}
      </button>
      <button
        :class="{ actif: onglet === 'bloques' }"
        data-test="onglet-bloques"
        @click="onglet = 'bloques'"
      >
        {{ t('messagerie.onglet.bloques') }}
      </button>
    </nav>
    <ProgressSpinner v-if="lignes === null" class="mnr-chargement" />
    <template v-else-if="onglet === 'bloques'">
      <p v-if="!blocages.length">{{ t('messagerie.aucun_blocage') }}</p>
      <ul class="mnr-liste">
        <li v-for="b in blocages" :key="b.id" data-test="blocage">
          <span>{{ b.nom || t('messagerie.membre') }}</span>
          <Button :label="t('messagerie.debloquer')" size="small" text @click="debloquer(b)" />
        </li>
      </ul>
    </template>
    <div v-else-if="!lignes.length" data-test="aucune-conversation">
      <p>{{ t('messagerie.vide') }}</p>
      <RouterLink to="/">{{ t('espace.voir_courses') }}</RouterLink>
    </div>
    <ul v-else class="mnr-liste">
      <li
        v-for="ligne in lignes"
        :key="ligne.id"
        :class="{ 'mnr-non-lu': ligne.non_lus }"
        data-test="conversation"
      >
        <RouterLink :to="`/moi/messages/${ligne.id}`" class="mnr-ligne">
          <LogoCourse :nom="ligne.autre.nom || '?'" :logo="ligne.autre.image" :taille="44" />
          <span class="mnr-corps">
            <span class="mnr-haut">
              <strong>{{
                ligne.autre.membre_supprime ? t('messagerie.membre_supprime') : ligne.autre.nom
              }}</strong>
              <small>{{ dateRelative(ligne.dernier_message_le, locale) }}</small>
            </span>
            <small class="mnr-doux">{{ ligne.course.nom }}</small>
            <span class="mnr-extrait">{{ ligne.extrait }}</span>
          </span>
          <span class="mnr-droite">
            <Tag
              v-if="badge(ligne)"
              :value="badge(ligne)!.texte"
              :severity="badge(ligne)!.severite"
            />
            <span v-if="ligne.non_lus" class="mnr-pastille" data-test="non-lus">{{
              ligne.non_lus
            }}</span>
          </span>
        </RouterLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.mnr-onglets {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid var(--mnr-bordure);
  margin-bottom: 12px;
}
.mnr-onglets button {
  padding: 8px 14px;
  border: none;
  background: none;
  font: inherit;
  font-weight: 600;
  color: var(--mnr-texte-doux);
  border-bottom: 3px solid transparent;
  cursor: pointer;
}
.mnr-onglets button.actif {
  color: var(--mnr-texte);
  border-bottom-color: var(--p-primary-color);
}
.mnr-liste {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mnr-liste > li {
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-liste > li[data-test='blocage'] {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 12px;
}
.mnr-ligne {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 10px 12px;
  color: inherit;
  text-decoration: none;
}
.mnr-corps {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}
.mnr-haut {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
.mnr-extrait {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--mnr-texte-doux);
}
.mnr-non-lu .mnr-extrait {
  color: var(--mnr-texte);
  font-weight: 600;
}
.mnr-droite {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.mnr-pastille {
  min-width: 22px;
  padding: 0 6px;
  border-radius: 11px;
  background: var(--p-primary-color);
  color: #fff;
  font-size: 0.8rem;
  text-align: center;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
