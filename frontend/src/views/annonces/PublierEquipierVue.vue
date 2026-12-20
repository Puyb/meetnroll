<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { conflit, useCoursePublication } from '@/annonces/publication'
import {
  annonceVide,
  appliquerPreremplissage,
  corpsAnnonce,
  type Eligibilite,
  type FormulaireAnnonce,
} from '@/annonces/types'
import { api, erreursDeChamps } from '@/api/client'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import { messageModeration } from '@/moderation'
import ResultatPublication from '@/components/annonces/ResultatPublication.vue'
import FormProfilEquipier from '@/components/profils/FormProfilEquipier.vue'
import { envoyerPhoto } from '@/profils/images'
import { corpsEquipier, equipierVide } from '@/profils/types'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()
const uid = route.params.uid as string
const { course, etat, chargerCourse } = useCoursePublication()

const aProfil = ref<boolean | null>(null)
const profil = ref(equipierVide())
const photo = ref<File | null>(null)
/** Photo refusee apres la creation du profil : le profil existe, on le signale seulement. */
const photoRefusee = ref('')
const eligibilite = ref<Eligibilite[] | null>(null)
const formulaire = ref<FormulaireAnnonce>(annonceVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const existante = ref<number | null>(null)
const creee = ref<{ id: number; publique: boolean } | null>(null)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)

async function preparerAnnonce() {
  const [elig, pre] = await Promise.all([
    api.GET('/api/v1/courses/{uid}/eligibilite/moi', { params: { path: { uid } } }),
    api.GET('/api/v1/courses/{uid}/annonces-equipiers/preremplissage', {
      params: { path: { uid } },
    }),
  ])
  eligibilite.value = elig.data ?? []
  if (pre.data) formulaire.value = appliquerPreremplissage(formulaire.value, pre.data)
}

onMounted(async () => {
  await chargerCourse(uid)
  if (etat.value !== 'ok') return
  const { data } = await api.GET('/api/v1/moi/profil-equipier')
  aProfil.value = !!data
  if (data) await preparerAnnonce()
})

async function creerProfil() {
  erreurs.value = {}
  envoi.value = true
  try {
    const { data, error } = await api.POST('/api/v1/moi/profil-equipier', {
      body: corpsEquipier(profil.value),
    })
    if (!data) {
      erreurs.value = erreursDeChamps(error)
      return
    }
    aProfil.value = true
    if (photo.value) {
      const resultat = await envoyerPhoto(photo.value)
      if (!resultat.ok) photoRefusee.value = resultat.erreur || t('profil.image_erreur')
      photo.value = null
    }
    await preparerAnnonce()
  } finally {
    envoi.value = false
  }
}

async function publier() {
  erreurs.value = {}
  existante.value = null
  envoi.value = true
  try {
    const { data, error, response } = await api.POST('/api/v1/courses/{uid}/annonces-equipiers', {
      params: { path: { uid } },
      body: { ...corpsAnnonce(formulaire.value, 'equipier'), turnstile_token: turnstile.value },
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
    <h1>{{ t('annonce.titre_equipier', { course: course.nom }) }}</h1>
    <Message v-if="etat === 'close'" severity="warn" data-test="inscriptions-closes">
      {{ t('annonce.inscriptions_closes') }}
    </Message>
    <ResultatPublication
      v-else-if="creee"
      :id="creee.id"
      :uid="uid"
      type="equipier"
      :publique="creee.publique"
    />
    <template v-else-if="aProfil === false">
      <p>{{ t('annonce.profil_requis') }}</p>
      <FormProfilEquipier
        v-model="profil"
        v-model:image="photo"
        :erreurs="erreurs"
        :envoi="envoi"
        :libelle-envoi="t('annonce.creer_profil_continuer')"
        @envoyer="creerProfil"
      />
    </template>
    <ProgressSpinner v-else-if="eligibilite === null" class="mnr-chargement" />
    <template v-else>
      <Message v-if="photoRefusee" severity="warn" data-test="image-refusee">
        {{ t('profil.image_non_enregistree', { erreur: photoRefusee }) }}
        <RouterLink to="/moi/profil-equipier">{{ t('profil.mon_profil') }}</RouterLink>
      </Message>
      <p>{{ t('annonce.intro') }}</p>
      <Message v-if="existante" severity="info" data-test="annonce-existante">
        {{ t('annonce.deja_une') }}
        <RouterLink :to="`/moi/annonces/equipier/${existante}`">{{
          t('annonce.modifier')
        }}</RouterLink>
      </Message>
      <FormAnnonce
        v-model="formulaire"
        :course="course"
        type="equipier"
        :eligibilite="eligibilite"
        :erreurs="erreurs"
        :envoi="envoi"
        :libelle-envoi="t('annonce.enregistrer')"
        @envoyer="publier"
      />
      <TurnstileWidget ref="widget" v-model="turnstile" />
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
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
