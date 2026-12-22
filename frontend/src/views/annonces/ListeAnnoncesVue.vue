<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import Paginator from 'primevue/paginator'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import {
  filtresDepuisQuery,
  filtresVides,
  nombreDeFiltres,
  queryDepuisFiltres,
  type Filtres,
} from '@/annonces/filtres'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import CarteAnnonceEquipe from '@/components/annonces/CarteAnnonceEquipe.vue'
import CarteAnnonceEquipier from '@/components/annonces/CarteAnnonceEquipier.vue'
import ChampLangues from '@/components/profils/ChampLangues.vue'
import { formaterDate } from '@/courses/format'
import type { CoursePublic, CourseTerminee } from '@/courses/types'
import { useReferentielsStore } from '@/stores/referentiels'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

type PageEquipes = components['schemas']['PageAnnoncesEquipes']
type PageEquipiers = components['schemas']['PageAnnoncesEquipiers']

const PAR_PAGE = 20
const { t, locale } = useI18n()
const route = useRoute()
const routeur = useRouter()
const referentiels = useReferentielsStore()

const uid = computed(() => route.params.uid as string)
const type = computed(() => (route.meta.typeListe as 'equipes' | 'equipiers') ?? 'equipes')
const etatCourse = ref<'chargement' | 'ok' | 'terminee' | 'introuvable'>('chargement')
const course = ref<CoursePublic | null>(null)
const terminee = ref<CourseTerminee | null>(null)
const filtres = ref<Filtres>(filtresVides())
const resultat = ref<PageEquipes | PageEquipiers | null>(null)
/** Type de la liste a laquelle appartient ``resultat`` (les deux onglets partagent la vue). */
const typeResultat = ref<'equipes' | 'equipiers' | null>(null)
/** Resultat de l'onglet affiche, jamais celui de l'autre onglet. */
const resultatAffiche = computed(() => (typeResultat.value === type.value ? resultat.value : null))
/** Numero de la derniere requete : une reponse arrivee apres une plus recente est ecartee. */
let derniereRequete = 0
const chargement = ref(false)
const panneauOuvert = ref(typeof window === 'undefined' || window.innerWidth >= 768)

onMounted(() => void referentiels.charger())

async function chargerCourse() {
  etatCourse.value = 'chargement'
  const { data, error, response } = await api.GET('/api/v1/courses/{uid}', {
    params: { path: { uid: uid.value } },
  })
  if (data) {
    course.value = data
    etatCourse.value = 'ok'
  } else if (response.status === 410) {
    terminee.value = error as CourseTerminee
    etatCourse.value = 'terminee'
  } else etatCourse.value = 'introuvable'
}

async function chargerListe() {
  if (etatCourse.value !== 'ok') return
  const numero = ++derniereRequete
  const typeDemande = type.value
  chargement.value = true
  try {
    const query = { ...queryDepuisFiltres(filtres.value), page: filtres.value.page }
    const params = { params: { path: { uid: uid.value }, query: query as never } }
    const { data } =
      typeDemande === 'equipes'
        ? await api.GET('/api/v1/courses/{uid}/annonces-equipes', params)
        : await api.GET('/api/v1/courses/{uid}/annonces-equipiers', params)
    if (numero !== derniereRequete) return
    resultat.value = data ?? null
    typeResultat.value = typeDemande
  } finally {
    if (numero === derniereRequete) chargement.value = false
  }
}

watch(
  uid,
  async () => {
    await chargerCourse()
    await chargerListe()
  },
  { immediate: true },
)

// URL -> filtres -> liste (retour arriere, lien partage, rechargement).
watch(
  () => [route.query, type.value],
  () => {
    filtres.value = filtresDepuisQuery(route.query)
    void chargerListe()
  },
  { immediate: true, deep: true },
)

/** Filtres -> URL ; un changement de filtre revient a la premiere page. */
function appliquer(page = 1) {
  void routeur.replace({ query: queryDepuisFiltres({ ...filtres.value, page }) })
}
function reinitialiser() {
  filtres.value = filtresVides()
  appliquer()
}

const categories = computed(() =>
  (course.value?.epreuves ?? []).flatMap((e) =>
    e.categories.map((c) => ({ id: c.id, nom: e.nom ? `${c.nom} (${e.nom})` : c.nom })),
  ),
)
const nbFiltres = computed(() => nombreDeFiltres(filtres.value))
</script>

<template>
  <PageIntrouvable v-if="etatCourse === 'introuvable'" />
  <section v-else-if="etatCourse === 'terminee' && terminee" data-test="course-terminee">
    <h1>{{ terminee.nom }}</h1>
    <p>{{ t('course.terminee', { date: formaterDate(terminee.date_course, locale) }) }}</p>
    <RouterLink to="/">{{ t('introuvable.retour') }}</RouterLink>
  </section>
  <ProgressSpinner v-else-if="etatCourse === 'chargement' || !course" class="mnr-chargement" />
  <section v-else class="mnr-liste-annonces">
    <header class="mnr-bandeau">
      <p class="mnr-retour">
        <RouterLink :to="`/courses/${course.uid}`">{{ course.nom }}</RouterLink> ·
        {{ formaterDate(course.date_course, locale) }}
      </p>
      <nav class="mnr-onglets">
        <RouterLink
          :to="`/courses/${course.uid}/equipes`"
          :class="{ actif: type === 'equipes' }"
          data-test="onglet-equipes"
        >
          {{ t('liste.onglet_equipes') }}
        </RouterLink>
        <RouterLink
          :to="`/courses/${course.uid}/equipiers`"
          :class="{ actif: type === 'equipiers' }"
          data-test="onglet-equipiers"
        >
          {{ t('liste.onglet_equipiers') }}
        </RouterLink>
      </nav>
      <Message v-if="course.periode === 'close'" severity="warn" data-test="inscriptions-closes">
        {{ t('course.inscriptions_closes') }}
      </Message>
      <Button
        v-else
        as="router-link"
        :to="`/courses/${course.uid}/publier/${type === 'equipes' ? 'equipier' : 'equipe'}`"
        :label="type === 'equipes' ? t('liste.publier_equipier') : t('liste.publier_equipe')"
        severity="secondary"
        data-test="publier"
      />
    </header>

    <details
      class="mnr-filtres"
      :open="panneauOuvert"
      @toggle="panneauOuvert = ($event.target as HTMLDetailsElement).open"
    >
      <summary>
        {{ t('liste.filtres') }}<span v-if="nbFiltres"> ({{ nbFiltres }})</span>
      </summary>
      <form class="mnr-filtres-grille" @submit.prevent="appliquer()">
        <div class="mnr-champ mnr-large">
          <label for="f-q">{{ t('liste.recherche') }}</label>
          <InputText
            id="f-q"
            v-model="filtres.q"
            type="search"
            data-test="filtre-q"
            @change="appliquer()"
          />
        </div>
        <div v-if="categories.length" class="mnr-champ">
          <label for="f-categorie">{{ t('liste.categorie') }}</label>
          <MultiSelect
            v-model="filtres.categorie"
            input-id="f-categorie"
            :options="categories"
            option-label="nom"
            option-value="id"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-langue">{{ t('liste.langues') }}</label>
          <ChampLangues
            v-model="filtres.langue"
            input-id="f-langue"
            @update:model-value="appliquer()"
          />
        </div>
        <div v-if="type === 'equipiers'" class="mnr-champ">
          <label for="f-sexe">{{ t('profil.champ.sexe') }}</label>
          <MultiSelect
            v-model="filtres.sexe"
            input-id="f-sexe"
            :options="referentiels.donnees?.sexes ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div v-if="type === 'equipiers'" class="mnr-champ">
          <label for="f-patins">{{ t('profil.champ.patins') }}</label>
          <MultiSelect
            v-model="filtres.patins"
            input-id="f-patins"
            :options="referentiels.donnees?.patins ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-niveau">{{ t('profil.champ.niveau') }}</label>
          <MultiSelect
            v-model="filtres.niveau"
            input-id="f-niveau"
            :options="referentiels.donnees?.niveaux ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-pratique">{{ t('profil.champ.pratiques') }}</label>
          <MultiSelect
            v-model="filtres.pratique"
            input-id="f-pratique"
            :options="referentiels.donnees?.pratiques ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-objectif">{{ t('annonce.champ.objectif') }}</label>
          <MultiSelect
            v-model="filtres.objectif"
            input-id="f-objectif"
            :options="referentiels.donnees?.objectifs ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-experience">{{ t('profil.champ.experience') }}</label>
          <MultiSelect
            v-model="filtres.experience"
            input-id="f-experience"
            :options="referentiels.donnees?.experiences ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-champ">
          <label for="f-participations">{{ t('liste.participations') }}</label>
          <MultiSelect
            v-model="filtres.participations"
            input-id="f-participations"
            :options="referentiels.donnees?.participations ?? []"
            option-label="libelle"
            option-value="valeur"
            @change="appliquer()"
          />
        </div>
        <div class="mnr-boutons-filtres">
          <Button type="submit" :label="t('liste.appliquer')" size="small" />
          <Button
            v-if="nbFiltres"
            :label="t('liste.reinitialiser')"
            size="small"
            text
            @click="reinitialiser"
          />
        </div>
      </form>
    </details>

    <ProgressSpinner v-if="chargement && !resultatAffiche" class="mnr-chargement" />
    <template v-else-if="resultatAffiche">
      <p class="mnr-total" data-test="total">
        {{
          type === 'equipes'
            ? t('liste.total_equipes', { n: resultatAffiche.total }, resultatAffiche.total)
            : t('liste.total_equipiers', { n: resultatAffiche.total }, resultatAffiche.total)
        }}
      </p>
      <p v-if="resultatAffiche.total === 0" data-test="liste-vide">
        {{
          nbFiltres
            ? t('liste.vide_filtres')
            : type === 'equipes'
              ? t('liste.vide_equipes')
              : t('liste.vide_equipiers')
        }}
      </p>
      <div class="mnr-grille" :class="{ 'mnr-attente': chargement }">
        <template v-if="type === 'equipes'">
          <CarteAnnonceEquipe
            v-for="a in (resultatAffiche as PageEquipes).items"
            :key="a.id"
            :annonce="a"
          />
        </template>
        <template v-else>
          <CarteAnnonceEquipier
            v-for="a in (resultatAffiche as PageEquipiers).items"
            :key="a.id"
            :annonce="a"
          />
        </template>
      </div>
      <Paginator
        v-if="resultatAffiche.total > PAR_PAGE"
        :first="(filtres.page - 1) * PAR_PAGE"
        :rows="PAR_PAGE"
        :total-records="resultatAffiche.total"
        @page="appliquer($event.page + 1)"
      />
    </template>
  </section>
</template>

<style scoped>
.mnr-bandeau {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 16px;
}
.mnr-bandeau :deep(a.p-button) {
  text-decoration: none;
}
.mnr-retour {
  margin: 0;
  color: var(--mnr-texte-doux);
}
.mnr-onglets {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid var(--mnr-bordure);
  width: 100%;
}
.mnr-onglets a {
  padding: 8px 14px;
  font-weight: 600;
  color: var(--mnr-texte-doux);
  text-decoration: none;
  border-bottom: 3px solid transparent;
}
.mnr-onglets a.actif {
  color: var(--mnr-texte);
  border-bottom-color: var(--p-primary-color);
}
.mnr-filtres {
  margin-bottom: 16px;
  padding: 10px 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-filtres summary {
  cursor: pointer;
  font-weight: 600;
}
.mnr-filtres-grille {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(220px, 100%), 1fr));
  gap: 12px;
  margin-top: 12px;
}
.mnr-large {
  grid-column: 1 / -1;
}
.mnr-filtres-grille :deep(.p-multiselect) {
  width: 100%;
}
.mnr-boutons-filtres {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}
.mnr-total {
  color: var(--mnr-texte-doux);
}
.mnr-grille {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr));
  gap: 16px;
  margin-bottom: 16px;
}
.mnr-attente {
  opacity: 0.6;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
