<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import BlocAlias from '@/components/courses/BlocAlias.vue'
import ProgressSpinner from 'primevue/progressspinner'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import BadgeEtat from '@/components/courses/BadgeEtat.vue'
import ChampsCourse from '@/components/courses/ChampsCourse.vue'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import {
  formulaireDepuis,
  reprendreErreurLogo,
  versApi,
  type FormulaireCourse,
} from '@/courses/outils'
import type { CourseProprietaire } from '@/courses/types'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()

const course = ref<CourseProprietaire | null>(null)
const introuvable = ref(false)
const formulaire = ref<FormulaireCourse | null>(null)
const erreurs = ref<Record<string, string>>({})
const erreurLogo = ref(reprendreErreurLogo()) // logo refuse a la creation (NouvelleCourseVue)
const enregistre = ref(false)
const envoi = ref(false)
const champFichier = ref<HTMLInputElement | null>(null)

function appliquer(donnees: CourseProprietaire) {
  course.value = donnees
  formulaire.value = formulaireDepuis(donnees)
}

async function charger(uid: string) {
  const { data, response } = await api.GET('/api/v1/courses/{uid}/gestion', {
    params: { path: { uid } },
  })
  if (data) appliquer(data)
  else if (response.status === 404) introuvable.value = true
}
watch(
  () => route.params.uid as string,
  (uid) => uid && charger(uid),
  { immediate: true },
)

async function enregistrer() {
  if (!course.value || !formulaire.value) return
  erreurs.value = {}
  enregistre.value = false
  envoi.value = true
  try {
    const ancienUid = course.value.uid
    const { data, error } = await api.PATCH('/api/v1/courses/{uid}', {
      params: { path: { uid: ancienUid } },
      body: versApi(formulaire.value),
    })
    if (data) {
      appliquer(data)
      enregistre.value = true
      if (data.uid !== ancienUid) await routeur.replace(`/mes-courses/${data.uid}`)
    } else {
      erreurs.value = erreursDeChamps(error)
    }
  } finally {
    envoi.value = false
  }
}

async function publication(publier: boolean) {
  if (!course.value) return
  const params = { params: { path: { uid: course.value.uid } } }
  const { data } = publier
    ? await api.POST('/api/v1/courses/{uid}/publier', params)
    : await api.POST('/api/v1/courses/{uid}/depublier', params)
  if (data) appliquer(data)
}

async function envoyerLogo(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  if (!fichier || !course.value) return
  erreurLogo.value = ''
  const corps = new FormData()
  corps.append('fichier', fichier)
  const { data, error } = await api.POST('/api/v1/courses/{uid}/logo', {
    params: { path: { uid: course.value.uid } },
    body: corps as unknown as { fichier: string },
  })
  champ.value = ''
  if (data) appliquer(data)
  else erreurLogo.value = erreursDeChamps(error).fichier ?? t('gestion.logo_erreur')
}

async function supprimerLogo() {
  if (!course.value) return
  const { data } = await api.DELETE('/api/v1/courses/{uid}/logo', {
    params: { path: { uid: course.value.uid } },
  })
  if (data) appliquer(data)
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!course || !formulaire" class="mnr-chargement" />
  <section v-else class="mnr-gestion">
    <p>
      <RouterLink to="/mes-courses">{{
        t('commun.retour_vers', { page: t('gestion.mes_courses') })
      }}</RouterLink>
    </p>
    <h1>{{ course.nom }}</h1>
    <Message v-if="course.origine_enduroller" severity="info" data-test="origine-enduroller">
      {{ t('gestion.origine_enduroller') }}
    </Message>

    <div class="mnr-bloc" data-test="bloc-etat">
      <BadgeEtat :etat="course.etat_affiche" />
      <template v-if="course.etat_affiche === 'en_attente_activation'">
        <p>{{ t('gestion.bloc.en_attente') }}</p>
        <p v-if="course.publiee">{{ t('gestion.bloc.publiee_apres_activation') }}</p>
      </template>
      <p v-else-if="course.etat_affiche === 'activee_non_publiee'">
        {{ t('gestion.bloc.activee_non_publiee') }}
      </p>
      <p v-else-if="course.visible">
        {{ t('gestion.bloc.visible') }}
        <RouterLink :to="`/courses/${course.uid}`">{{ t('gestion.voir') }}</RouterLink>
      </p>
      <p v-else-if="course.etat_affiche === 'terminee'">{{ t('gestion.bloc.terminee') }}</p>
      <div class="mnr-boutons">
        <Button
          v-if="!course.publiee && course.etat_affiche !== 'terminee'"
          :label="t('gestion.publier')"
          data-test="publier"
          @click="publication(true)"
        />
        <Button
          v-if="course.publiee"
          :label="t('gestion.depublier')"
          severity="secondary"
          data-test="depublier"
          @click="publication(false)"
        />
        <Button
          as="router-link"
          :to="`/mes-courses/${course.uid}/categories`"
          :label="t('gestion.gerer_categories', { n: course.categories.length })"
          severity="secondary"
          outlined
        />
      </div>
    </div>

    <div class="mnr-bloc">
      <h2>{{ t('gestion.logo') }}</h2>
      <div class="mnr-logo">
        <LogoCourse :nom="course.nom" :logo="course.logo" :taille="96" />
        <div class="mnr-boutons">
          <input
            ref="champFichier"
            type="file"
            accept="image/*"
            class="mnr-fichier"
            data-test="fichier-logo"
            @change="envoyerLogo"
          />
          <Button
            :label="course.logo ? t('gestion.changer_logo') : t('gestion.ajouter_logo')"
            severity="secondary"
            outlined
            @click="champFichier?.click()"
          />
          <Button
            v-if="course.logo"
            :label="t('gestion.supprimer_logo')"
            severity="danger"
            text
            @click="supprimerLogo"
          />
        </div>
      </div>
      <small v-if="erreurLogo" class="mnr-erreur">{{ erreurLogo }}</small>
    </div>

    <form novalidate class="mnr-bloc" @submit.prevent="enregistrer">
      <h2>{{ t('gestion.informations') }}</h2>
      <ChampsCourse v-model="formulaire" :erreurs="erreurs" />
      <Message v-if="erreurs.__all__" severity="error">{{ erreurs.__all__ }}</Message>
      <Message v-if="enregistre" severity="success" data-test="enregistre">
        {{ t('gestion.enregistre') }}
      </Message>
      <Button type="submit" :label="t('gestion.enregistrer')" :loading="envoi" />
    </form>
    <BlocAlias :uid="course.uid" />
  </section>
</template>

<style scoped>
.mnr-gestion {
  max-width: 640px;
}
.mnr-bloc {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 20px;
  padding: 16px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-bloc > :deep(.mnr-champs-course) {
  width: 100%;
}
.mnr-bloc h2 {
  margin: 0;
  font-size: 1.1rem;
}
.mnr-bloc p {
  margin: 0;
}
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mnr-boutons :deep(a) {
  text-decoration: none;
}
.mnr-logo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
}
.mnr-fichier {
  display: none;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
