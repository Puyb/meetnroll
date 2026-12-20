<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import {
  annonceDepuis,
  corpsAnnonce,
  type Eligibilite,
  type FormulaireAnnonce,
  type TypeAnnonce,
} from '@/annonces/types'
import { api, erreursDeChamps } from '@/api/client'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import type { components } from '@/api/schema'
import type { CoursePublic } from '@/courses/types'

type CorpsEquipe = components['schemas']['AnnonceEquipeIn']
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()
const type = route.params.type as TypeAnnonce
const id = Number(route.params.id)

const etat = ref<'chargement' | 'ok' | 'introuvable' | 'course_terminee' | 'close'>('chargement')
const course = ref<CoursePublic | null>(null)
const titre = ref('')
const eligibilite = ref<Eligibilite[] | null>(null)
const formulaire = ref<FormulaireAnnonce | null>(null)
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const enregistre = ref(false)
const STATUTS_FIGES = ['pourvue', 'expiree', 'suspendue']

onMounted(async () => {
  const { data } =
    type === 'equipier'
      ? await api.GET('/api/v1/moi/annonces-equipiers/{id}', { params: { path: { id } } })
      : await api.GET('/api/v1/moi/annonces-equipes/{id}', { params: { path: { id } } })
  if (!data) {
    etat.value = 'introuvable'
    return
  }
  titre.value = 'nom' in data.profil ? data.profil.nom : data.profil.pseudo
  formulaire.value = annonceDepuis(data)
  const reponse = await api.GET('/api/v1/courses/{uid}', {
    params: { path: { uid: data.course_uid } },
  })
  if (!reponse.data) {
    etat.value = 'course_terminee'
    return
  }
  course.value = reponse.data
  if (type === 'equipier') {
    const elig = await api.GET('/api/v1/courses/{uid}/eligibilite/moi', {
      params: { path: { uid: data.course_uid } },
    })
    eligibilite.value = elig.data ?? []
  }
  etat.value = STATUTS_FIGES.includes(data.statut) ? 'close' : 'ok'
})

async function enregistrer() {
  if (!formulaire.value) return
  erreurs.value = {}
  enregistre.value = false
  envoi.value = true
  try {
    const corps = corpsAnnonce(formulaire.value, type)
    const { data, error } =
      type === 'equipier'
        ? await api.PUT('/api/v1/annonces-equipiers/{id}', {
            params: { path: { id } },
            body: corps,
          })
        : await api.PUT('/api/v1/annonces-equipes/{id}', {
            params: { path: { id } },
            body: corps as CorpsEquipe,
          })
    if (data) {
      formulaire.value = annonceDepuis(data)
      enregistre.value = true
    } else erreurs.value = erreursDeChamps(error)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <PageIntrouvable v-if="etat === 'introuvable'" />
  <ProgressSpinner v-else-if="etat === 'chargement'" class="mnr-chargement" />
  <Message v-else-if="etat === 'course_terminee'" severity="info">
    {{ t('annonce.course_terminee') }}
  </Message>
  <section v-else-if="course && formulaire" class="mnr-modifier">
    <p>
      <RouterLink :to="`/courses/${course.uid}`">{{
        t('commun.retour_vers', { page: course.nom })
      }}</RouterLink>
    </p>
    <h1>{{ t('annonce.modifier_titre', { course: course.nom }) }}</h1>
    <p class="mnr-doux">{{ titre }}</p>
    <Message v-if="etat === 'close'" severity="warn" data-test="non-modifiable">
      {{ t('annonce.non_modifiable') }}
    </Message>
    <template v-else>
      <FormAnnonce
        v-model="formulaire"
        :course="course"
        :type="type"
        :eligibilite="eligibilite"
        :erreurs="erreurs"
        :envoi="envoi"
        @envoyer="enregistrer"
      />
      <Message v-if="enregistre" severity="success" data-test="enregistre">
        {{ t('annonce.enregistree') }}
      </Message>
    </template>
  </section>
</template>

<style scoped>
.mnr-modifier {
  max-width: 680px;
}
.mnr-modifier > :deep(.p-message) {
  margin: 16px 0;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
