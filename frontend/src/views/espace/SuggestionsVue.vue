<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import { nomLangue } from '@/annonces/affichage'
import { useReferentielsStore } from '@/stores/referentiels'
import { useSuggestionsStore } from '@/stores/suggestions'

/** Onglet « Suggestions » (fiche 5.4) : une liste par annonce active, explication en codes. */
type Groupe = components['schemas']['GroupeSuggestionsOut']
type Suggestion = components['schemas']['SuggestionOut']

const { t, locale } = useI18n()
const referentiels = useReferentielsStore()
const badge = useSuggestionsStore()
const groupes = ref<Groupe[]>([])
const charge = ref(false)
const choisi = ref<string | null>(null)
const masquee = ref<{ suggestion: Suggestion; groupe: Groupe; index: number } | null>(null)
let minuterie: ReturnType<typeof setTimeout> | null = null

const cle = (g: Groupe) => `${g.annonce.type}:${g.annonce.id}`
const options = computed(() =>
  groupes.value.map((g) => ({
    valeur: cle(g),
    libelle: `${g.annonce.libelle || t('suggestions.mon_annonce')} · ${g.annonce.course_nom}`,
  })),
)
const groupe = computed(() => groupes.value.find((g) => cle(g) === choisi.value) ?? null)

async function charger() {
  const { data } = await api.GET('/api/v1/suggestions')
  groupes.value = data ?? []
  if (!groupe.value) choisi.value = groupes.value[0] ? cle(groupes.value[0]) : null
  charge.value = true
}

/** Marque comme vues les suggestions affichees ; le badge du menu suit. */
async function marquerVues(g: Groupe | null) {
  const ids = g?.suggestions.filter((s) => s.nouvelle).map((s) => s.id) ?? []
  if (!ids.length) return
  await api.POST('/api/v1/suggestions/vues', { body: { ids } })
  void badge.rafraichir()
}

watch(groupe, (g) => void marquerVues(g))

/** Codes du moteur -> libelles ; « non_renseigne » n'affiche rien. */
const libellesCriteres = computed<Record<string, string>>(() => ({
  'objectif.identique': t('suggestions.critere.objectif.identique'),
  'objectif.proche': t('suggestions.critere.objectif.proche'),
  'objectif.eloigne': t('suggestions.critere.objectif.eloigne'),
  'niveau.identique': t('suggestions.critere.niveau.identique'),
  'niveau.proche': t('suggestions.critere.niveau.proche'),
  'niveau.eloigne': t('suggestions.critere.niveau.eloigne'),
  'experience.identique': t('suggestions.critere.experience.identique'),
  'experience.proche': t('suggestions.critere.experience.proche'),
  'experience.eloigne': t('suggestions.critere.experience.eloigne'),
}))

function explications(s: Suggestion) {
  return s.explication.criteres
    .map((c) => libellesCriteres.value[`${c.critere}.${c.proximite}`])
    .filter((l): l is string => !!l)
}

function lienContact(s: Suggestion) {
  if (s.cible.equipe) {
    const a = s.cible.equipe
    return `/courses/${a.course_uid}/equipes/${a.id}/candidater`
  }
  const a = s.cible.equipier!
  return `/courses/${a.course_uid}/equipiers/${a.id}/contacter`
}

function lienFiche(s: Suggestion) {
  if (s.cible.equipe) return `/courses/${s.cible.equipe.course_uid}/equipes/${s.cible.equipe.id}`
  const a = s.cible.equipier!
  return `/courses/${a.course_uid}/equipiers/${a.id}`
}

function langues(codes: string[]) {
  return codes.map((c) => nomLangue(c, locale.value)).join(', ')
}

async function ecarter(g: Groupe, s: Suggestion) {
  const index = g.suggestions.indexOf(s)
  g.suggestions.splice(index, 1)
  masquee.value = { suggestion: s, groupe: g, index }
  if (minuterie) clearTimeout(minuterie)
  minuterie = setTimeout(() => (masquee.value = null), 5000)
  await api.POST('/api/v1/suggestions/{id}/ecarter', { params: { path: { id: s.id } } })
}

async function annuler() {
  const m = masquee.value
  if (!m) return
  masquee.value = null
  m.groupe.suggestions.splice(m.index, 0, m.suggestion)
  await api.DELETE('/api/v1/suggestions/{id}/ecarter', {
    params: { path: { id: m.suggestion.id } },
  })
}

async function publier(g: Groupe) {
  const { data } = await api.POST('/api/v1/annonces-equipiers/{id}/publier', {
    params: { path: { id: g.annonce.id } },
  })
  if (data) g.annonce.publique = true
}

onMounted(() => {
  void referentiels.charger()
  void charger()
})
onBeforeUnmount(() => {
  if (minuterie) clearTimeout(minuterie)
})
</script>

<template>
  <section class="mnr-suggestions">
    <h1>{{ t('suggestions.titre') }}</h1>
    <p v-if="charge && !groupes.length" data-test="aucune-annonce">
      {{ t('suggestions.aucune_annonce') }}
      <RouterLink to="/">{{ t('suggestions.voir_courses') }}</RouterLink>
    </p>
    <template v-if="groupe">
      <div v-if="groupes.length > 1" class="mnr-champ">
        <label for="sg-annonce">{{ t('suggestions.annonce') }}</label>
        <Select
          v-model="choisi"
          input-id="sg-annonce"
          :options="options"
          option-label="libelle"
          option-value="valeur"
          data-test="choix-annonce"
        />
      </div>
      <p v-else class="mnr-annonce-unique">{{ options[0]?.libelle }}</p>

      <Message
        v-if="groupe.annonce.type === 'equipier' && !groupe.annonce.publique"
        severity="info"
        data-test="bandeau-privee"
      >
        {{ t('suggestions.annonce_privee') }}
        <Button
          :label="t('suggestions.publier')"
          size="small"
          text
          data-test="publier"
          @click="publier(groupe)"
        />
      </Message>

      <p v-if="!groupe.suggestions.length" data-test="aucune-suggestion">
        {{ t('suggestions.aucune') }}
        <RouterLink to="/compte#emails">{{ t('suggestions.preferences') }}</RouterLink>
      </p>
      <article
        v-for="s in groupe.suggestions"
        :key="s.id"
        class="mnr-carte-suggestion"
        data-test="suggestion"
      >
        <header>
          <template v-if="s.cible.equipe">
            <LogoCourse
              :nom="s.cible.equipe.profil.nom"
              :logo="s.cible.equipe.profil.logo_url"
              :taille="48"
            />
            <div>
              <h2>
                <RouterLink :to="lienFiche(s)">{{ s.cible.equipe.profil.nom }}</RouterLink>
              </h2>
              <p>{{ t('liste.places', { n: s.cible.equipe.places }, s.cible.equipe.places) }}</p>
              <Tag
                v-if="s.cible.equipe.en_formation"
                :value="t('formation.badge')"
                severity="warn"
                data-test="badge-formation"
              />
            </div>
          </template>
          <template v-else-if="s.cible.equipier">
            <LogoCourse
              :nom="s.cible.equipier.profil.pseudo"
              :logo="s.cible.equipier.profil.photo_url"
              :taille="48"
            />
            <div>
              <h2>
                <RouterLink :to="lienFiche(s)">{{ s.cible.equipier.profil.pseudo }}</RouterLink>
              </h2>
              <p>
                {{ referentiels.libelle('sexes', s.cible.equipier.profil.sexe) }} ·
                {{ referentiels.libelle('niveaux', s.cible.equipier.profil.niveau) }}
              </p>
            </div>
          </template>
          <span
            class="mnr-score"
            :title="t('suggestions.score')"
            :style="{ '--mnr-score': `${s.score}%` }"
            data-test="score"
          >
            {{ t('suggestions.pourcentage', { n: s.score }) }}
          </span>
        </header>
        <p v-if="s.nouvelle" class="mnr-nouvelle">
          <Tag :value="t('suggestions.nouvelle')" severity="info" />
        </p>
        <ul class="mnr-explication" data-test="explication">
          <li v-for="e in explications(s)" :key="e">{{ e }}</li>
        </ul>
        <dl>
          <template v-if="s.explication.categories_communes.length">
            <dt>{{ t('suggestions.categories_communes') }}</dt>
            <dd>{{ s.explication.categories_communes.map((c) => c.nom).join(', ') }}</dd>
          </template>
          <dt>{{ t('suggestions.langues_communes') }}</dt>
          <dd>{{ langues(s.explication.langues_communes) }}</dd>
          <dt>{{ t('annonce.champ.objectif') }}</dt>
          <dd>
            {{ referentiels.libelle('objectifs', (s.cible.equipe ?? s.cible.equipier)!.objectif) }}
          </dd>
          <template v-if="s.cible.equipier?.participations_course">
            <dt>{{ t('liste.participations') }}</dt>
            <dd>
              {{ referentiels.libelle('participations', s.cible.equipier.participations_course) }}
            </dd>
          </template>
        </dl>
        <div class="mnr-actions">
          <Button
            as="router-link"
            :to="lienContact(s)"
            :label="t('liste.contacter')"
            data-test="contacter"
          />
          <Button
            :label="t('suggestions.pas_interesse')"
            severity="secondary"
            text
            data-test="ecarter"
            @click="ecarter(groupe, s)"
          />
        </div>
      </article>
    </template>

    <div v-if="masquee" class="mnr-toast" role="status" data-test="toast-masquee">
      {{ t('suggestions.masquee') }}
      <Button
        :label="t('suggestions.annuler')"
        text
        size="small"
        data-test="annuler"
        @click="annuler"
      />
    </div>
  </section>
</template>

<style scoped>
.mnr-suggestions {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mnr-champ {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-width: 420px;
}
.mnr-annonce-unique {
  font-weight: 600;
  margin: 0;
}
.mnr-carte-suggestion {
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.mnr-carte-suggestion header {
  display: flex;
  align-items: center;
  gap: 12px;
}
.mnr-carte-suggestion header > div {
  flex: 1;
  min-width: 0;
}
.mnr-carte-suggestion h2 {
  font-size: 1.1rem;
  margin: 0;
}
.mnr-carte-suggestion header p {
  margin: 2px 0 0;
  color: var(--mnr-texte-doux);
}
.mnr-score {
  font-size: 0.85rem;
  color: var(--mnr-texte-doux);
  white-space: nowrap;
  padding-bottom: 4px;
  background: linear-gradient(var(--p-primary-500), var(--p-primary-500)) bottom left /
    var(--mnr-score) 3px no-repeat;
}
.mnr-nouvelle {
  margin: 0;
}
.mnr-explication {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  list-style: none;
  padding: 0;
  margin: 0;
}
.mnr-explication li {
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 0.85rem;
}
dl {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 4px 12px;
  margin: 0;
}
dt {
  color: var(--mnr-texte-doux);
}
dd {
  margin: 0;
}
.mnr-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.mnr-toast {
  position: fixed;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  background: var(--mnr-texte);
  color: #fff;
  border-radius: 8px;
  padding: 6px 8px 6px 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100vw - 32px);
}
.mnr-toast :deep(.p-button) {
  color: #fff;
}
</style>
