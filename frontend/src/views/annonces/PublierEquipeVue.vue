<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import RadioButton from 'primevue/radiobutton'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { conflit, useCoursePublication } from '@/annonces/publication'
import {
  annonceVide,
  appliquerPreremplissage,
  corpsAnnonce,
  type FormulaireAnnonce,
} from '@/annonces/types'
import { api, erreursDeChamps } from '@/api/client'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import { messageModeration } from '@/moderation'
import ResultatPublication from '@/components/annonces/ResultatPublication.vue'
import type { components } from '@/api/schema'
import type { EquipeProprietaire } from '@/profils/types'

type CorpsEquipe = components['schemas']['AnnonceEquipeIn']
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()
const uid = route.params.uid as string
const { course, etat, chargerCourse } = useCoursePublication()

const equipes = ref<EquipeProprietaire[] | null>(null)
const equipeId = ref<number | null>(route.query.equipe ? Number(route.query.equipe) : null)
const formulaire = ref<FormulaireAnnonce>(annonceVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const existante = ref<number | null>(null)
const creee = ref<{ id: number; publique: boolean } | null>(null)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)
const retour = `/courses/${uid}/publier/equipe`

onMounted(async () => {
  await chargerCourse(uid)
  if (etat.value !== 'ok') return
  const { data } = await api.GET('/api/v1/moi/equipes')
  equipes.value = data ?? []
  if (equipeId.value === null && equipes.value.length === 1) equipeId.value = equipes.value[0]!.id
})

watch(
  equipeId,
  async (id) => {
    existante.value = null
    formulaire.value = annonceVide()
    if (id === null) return
    const { data } = await api.GET('/api/v1/courses/{uid}/annonces-equipes/preremplissage', {
      params: { path: { uid }, query: { profil: id } },
    })
    if (data) formulaire.value = appliquerPreremplissage(formulaire.value, data)
  },
  { immediate: true },
)

async function publier() {
  if (equipeId.value === null) return
  erreurs.value = {}
  existante.value = null
  envoi.value = true
  try {
    const { data, error, response } = await api.POST('/api/v1/courses/{uid}/annonces-equipes', {
      params: { path: { uid } },
      body: {
        ...(corpsAnnonce(formulaire.value, 'equipe') as CorpsEquipe),
        profil_equipe_id: equipeId.value,
        turnstile_token: turnstile.value,
        jeton_enduroller: '',
      },
    })
    widget.value?.reinitialiser()
    if (data) creee.value = { id: data.id, publique: data.publique }
    else if (response.status === 409 && conflit(error).code === 'annonce_existante') {
      existante.value = conflit(error).id ?? null
    } else erreurs.value = { __all__: messageModeration(error, t) ?? '', ...erreursDeChamps(error) }
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <PageIntrouvable v-if="etat === 'introuvable'" />
  <ProgressSpinner v-else-if="etat === 'chargement' || !course" class="mnr-chargement" />
  <section v-else class="mnr-publier">
    <p>
      <RouterLink :to="`/courses/${uid}`">{{
        t('commun.retour_vers', { page: course.nom })
      }}</RouterLink>
    </p>
    <h1>{{ t('annonce.titre_equipe', { course: course.nom }) }}</h1>
    <Message v-if="etat === 'close'" severity="warn" data-test="inscriptions-closes">
      {{ t('annonce.inscriptions_closes') }}
    </Message>
    <ResultatPublication
      v-else-if="creee"
      :id="creee.id"
      :uid="uid"
      type="equipe"
      :publique="creee.publique"
    />
    <ProgressSpinner v-else-if="equipes === null" class="mnr-chargement" />
    <template v-else>
      <fieldset class="mnr-choix-equipe" data-test="choix-equipe">
        <legend>{{ t('annonce.quelle_equipe') }}</legend>
        <label v-for="equipe in equipes" :key="equipe.id">
          <RadioButton v-model="equipeId" :value="equipe.id" />
          {{ equipe.nom }}
        </label>
        <p v-if="equipes.length === 0">{{ t('annonce.aucune_equipe') }}</p>
        <RouterLink
          :to="{ path: '/moi/equipes/nouvelle', query: { next: retour } }"
          data-test="creer-equipe"
        >
          {{ t('annonce.creer_equipe') }}
        </RouterLink>
      </fieldset>
      <template v-if="equipeId !== null">
        <Message v-if="existante" severity="info" data-test="annonce-existante">
          {{ t('annonce.deja_une_equipe') }}
          <RouterLink :to="`/moi/annonces/equipe/${existante}`">{{
            t('annonce.modifier')
          }}</RouterLink>
        </Message>
        <FormAnnonce
          v-model="formulaire"
          :course="course"
          type="equipe"
          :erreurs="erreurs"
          :envoi="envoi"
          :libelle-envoi="t('annonce.enregistrer')"
          @envoyer="publier"
        />
        <TurnstileWidget ref="widget" v-model="turnstile" />
      </template>
    </template>
  </section>
</template>

<style scoped>
.mnr-publier {
  max-width: 680px;
}
.mnr-publier > :deep(.p-message) {
  margin-bottom: 16px;
}
.mnr-choix-equipe {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0 0 16px;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-choix-equipe legend {
  font-weight: 600;
  padding: 0 6px;
}
.mnr-choix-equipe label {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
