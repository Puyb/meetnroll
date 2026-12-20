<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import type { components } from '@/api/schema'

/**
 * Lien « toujours d'actualite ? » d'un e-mail (fiche 2.8). Le lien ne fait rien tout seul :
 * l'action n'est executee qu'apres un clic sur le bouton (les scanners suivent les liens).
 */
type Etat = components['schemas']['ActualiteOut']
const { t } = useI18n()
const route = useRoute()
const jeton = route.params.jeton as string

const etat = ref<Etat | null>(null)
const erreur = ref('')
const fait = ref(false)
const envoi = ref(false)

onMounted(async () => {
  const { data, response } = await api.GET('/api/v1/annonces/actualite', {
    params: { query: { jeton } },
  })
  if (data) etat.value = data
  else
    erreur.value =
      response.status === 400 ? t('actualite.lien_invalide') : t('commun.erreur_chargement')
})

const question = computed(() => {
  if (!etat.value) return ''
  const course = etat.value.course_nom
  if (etat.value.action === 'confirmer') return t('actualite.question_confirmer', { course })
  if (etat.value.action === 'desactiver') return t('actualite.question_desactiver', { course })
  return t('actualite.question_reactiver', { course })
})
const bouton = computed(() => {
  if (etat.value?.action === 'confirmer') return t('actualite.bouton_confirmer')
  if (etat.value?.action === 'desactiver') return t('actualite.bouton_desactiver')
  return t('actualite.bouton_reactiver')
})

async function executer() {
  envoi.value = true
  erreur.value = ''
  try {
    const { data, error, response } = await api.POST('/api/v1/annonces/actualite', {
      body: { jeton },
    })
    if (data) {
      etat.value = data
      fait.value = true
    } else if (response.status === 400) erreur.value = t('actualite.lien_invalide')
    else erreur.value = erreursDeChamps(error).__all__ ?? t('actualite.impossible')
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="mnr-actualite">
    <h1>{{ t('actualite.titre') }}</h1>
    <ProgressSpinner v-if="!etat && !erreur" class="mnr-chargement" />
    <Message v-if="erreur" severity="error" data-test="erreur">{{ erreur }}</Message>
    <template v-if="etat">
      <Message v-if="fait" severity="success" data-test="fait">
        {{
          etat.action === 'confirmer'
            ? t('actualite.fait_confirmer')
            : etat.action === 'desactiver'
              ? t('actualite.fait_desactiver')
              : t('actualite.fait_reactiver')
        }}
      </Message>
      <template v-else>
        <p data-test="question">{{ question }}</p>
        <Button :label="bouton" :loading="envoi" data-test="executer" @click="executer" />
      </template>
    </template>
    <p class="mnr-liens">
      <RouterLink to="/moi/annonces">{{ t('espace.annonces') }}</RouterLink>
      <RouterLink v-if="etat" :to="`/courses/${etat.course_uid}`">{{ etat.course_nom }}</RouterLink>
    </p>
  </section>
</template>

<style scoped>
.mnr-actualite {
  max-width: 560px;
}
.mnr-liens {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-top: 24px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
