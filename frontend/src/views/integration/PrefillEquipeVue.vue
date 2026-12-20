<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import RadioButton from 'primevue/radiobutton'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { conflit } from '@/annonces/publication'
import { annonceVide, corpsAnnonce, type FormulaireAnnonce } from '@/annonces/types'
import { api, erreursDeChamps } from '@/api/client'
import type { components } from '@/api/schema'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import ResultatPublication from '@/components/annonces/ResultatPublication.vue'
import FormProfilEquipe from '@/components/profils/FormProfilEquipe.vue'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import type { CoursePublic } from '@/courses/types'
import { messageModeration } from '@/moderation'
import { corpsEquipe, equipeVide, type FormulaireEquipe } from '@/profils/types'
import { useAuthStore } from '@/stores/auth'

/**
 * Lien d'enduroller apres l'inscription d'une equipe (fiche 7.3) : profil d'equipe et annonce
 * preremplis. Sans compte, on passe par l'inscription (e-mail prerempli) ou la connexion, puis
 * on revient sur cette page : le jeton reste dans l'adresse.
 */
type Prefill = components['schemas']['PrefillEquipeOut']
type CorpsEquipe = components['schemas']['AnnonceEquipeCreationIn']

const { t } = useI18n()
const route = useRoute()
const auth = useAuthStore()
const jeton = typeof route.query.jeton === 'string' ? route.query.jeton : ''

const prefill = ref<Prefill | null>(null)
const erreurJeton = ref<string | null>(null)
const course = ref<CoursePublic | null>(null)
const profilChoisi = ref<number | 'nouveau'>('nouveau')
const profil = ref<FormulaireEquipe>(equipeVide())
const annonce = ref<FormulaireAnnonce>(annonceVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)
const creee = ref<{ id: number; publique: boolean } | null>(null)
const existante = ref<number | null>(null)

const retour = computed(() => route.fullPath)

onMounted(async () => {
  const { data, error } = await api.POST('/api/v1/integration/prefill/equipe', {
    body: { jeton },
  })
  if (!data) {
    erreurJeton.value = (error as { erreur?: string } | undefined)?.erreur ?? 'jeton_invalide'
    return
  }
  prefill.value = data
  profil.value = { ...profil.value, nom: data.nom, pays: data.pays || 'FR' }
  annonce.value = {
    ...annonce.value,
    categories: data.categorie ? [data.categorie] : [],
    places: data.places ?? null,
    composition_h: data.composition_h ?? null,
    composition_f: data.composition_f ?? null,
  }
  if (data.profils_existants.length) profilChoisi.value = data.profils_existants[0]!
  const reponse = await api.GET('/api/v1/courses/{uid}', {
    params: { path: { uid: data.course.uid } },
  })
  course.value = reponse.data ?? null
})

const messagesErreur = computed<Record<string, string>>(() => ({
  jeton_invalide: t('prefill.jeton_invalide'),
  jeton_expire: t('prefill.jeton_expire'),
  course_introuvable: t('prefill.course_introuvable'),
}))

async function publier() {
  erreurs.value = {}
  existante.value = null
  envoi.value = true
  try {
    let profilId = profilChoisi.value
    if (profilId === 'nouveau') {
      const reponse = await api.POST('/api/v1/moi/equipes', {
        body: corpsEquipe(profil.value),
      })
      if (!reponse.data) {
        erreurs.value = erreursDeChamps(reponse.error)
        return
      }
      profilId = reponse.data.id
      profilChoisi.value = profilId
    }
    const { data, error, response } = await api.POST('/api/v1/courses/{uid}/annonces-equipes', {
      params: { path: { uid: prefill.value!.course.uid } },
      body: {
        ...(corpsAnnonce(annonce.value, 'equipe') as CorpsEquipe),
        profil_equipe_id: profilId,
        turnstile_token: turnstile.value,
        jeton_enduroller: jeton,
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
  <section class="mnr-prefill">
    <h1>{{ t('prefill.titre') }}</h1>
    <Message v-if="erreurJeton" severity="error" data-test="erreur-jeton">
      {{ messagesErreur[erreurJeton] ?? messagesErreur.jeton_invalide }}
      <RouterLink to="/">{{ t('prefill.accueil') }}</RouterLink>
    </Message>
    <ProgressSpinner v-else-if="!prefill" class="mnr-chargement" />
    <Message
      v-else-if="prefill.course.periode !== 'ouverte' || !prefill.course.visible"
      severity="warn"
      data-test="course-fermee"
    >
      {{ t('prefill.course_fermee', { course: prefill.course.nom }) }}
      <RouterLink :to="`/courses/${prefill.course.uid}`">{{ t('prefill.voir_course') }}</RouterLink>
    </Message>
    <ResultatPublication
      v-else-if="creee"
      :id="creee.id"
      :uid="prefill.course.uid"
      type="equipe"
      :publique="creee.publique"
    />
    <div v-else-if="!auth.connecte" class="mnr-compte" data-test="compte-requis">
      <p>{{ t('prefill.intro', { course: prefill.course.nom }) }}</p>
      <p>{{ t('prefill.compte') }}</p>
      <div class="mnr-boutons">
        <Button
          as="router-link"
          :to="{ path: '/inscription', query: { email: prefill.email, next: retour } }"
          :label="t('prefill.creer_compte')"
          data-test="creer-compte"
        />
        <Button
          as="router-link"
          :to="{ path: '/connexion', query: { next: retour } }"
          :label="t('prefill.se_connecter')"
          severity="secondary"
          data-test="se-connecter"
        />
      </div>
    </div>
    <ProgressSpinner v-else-if="!course" class="mnr-chargement" />
    <form v-else novalidate data-test="form-prefill" @submit.prevent="publier">
      <p>{{ t('prefill.intro', { course: prefill.course.nom }) }}</p>
      <Message v-if="existante" severity="info" data-test="annonce-existante">
        {{ t('annonce.deja_une_equipe') }}
        <RouterLink :to="`/moi/annonces/equipe/${existante}`">{{
          t('annonce.modifier')
        }}</RouterLink>
      </Message>
      <fieldset v-if="prefill.profils_existants.length" class="mnr-choix" data-test="choix-profil">
        <legend>{{ t('prefill.reutiliser') }}</legend>
        <label v-for="id in prefill.profils_existants" :key="id">
          <RadioButton v-model="profilChoisi" :value="id" />
          {{ t('prefill.profil_existant', { nom: prefill.nom }) }}
        </label>
        <label>
          <RadioButton v-model="profilChoisi" value="nouveau" />
          {{ t('prefill.nouveau_profil') }}
        </label>
      </fieldset>
      <FormProfilEquipe
        v-if="profilChoisi === 'nouveau'"
        v-model="profil"
        :erreurs="erreurs"
        integre
      />
      <FormAnnonce v-model="annonce" :course="course" type="equipe" :erreurs="erreurs" integre />
      <TurnstileWidget ref="widget" v-model="turnstile" />
      <Button type="submit" :label="t('prefill.publier')" :loading="envoi" data-test="publier" />
    </form>
  </section>
</template>

<style scoped>
.mnr-prefill {
  max-width: 680px;
}
.mnr-prefill form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mnr-prefill form > .p-button {
  align-self: flex-start;
}
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mnr-choix {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
  padding: 14px;
}
.mnr-choix label {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
