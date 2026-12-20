<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import ChampImage from '@/components/profils/ChampImage.vue'
import FormProfilEquipier from '@/components/profils/FormProfilEquipier.vue'
import { destinationSure } from '@/navigation'
import { envoyerPhoto } from '@/profils/images'
import {
  corpsEquipier,
  equipierDepuis,
  equipierVide,
  type EquipierProprietaire,
  type FormulaireEquipier,
} from '@/profils/types'

const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()

const charge = ref(false)
const profil = ref<EquipierProprietaire | null>(null)
const formulaire = ref<FormulaireEquipier>(equipierVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const enregistre = ref(false)
const photoEnAttente = ref<File | null>(null)
const erreurPhoto = ref('')
const envoiPhoto = ref(false)
const champImage = ref<InstanceType<typeof ChampImage> | null>(null)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/moi/profil-equipier')
  if (data) {
    profil.value = data
    formulaire.value = equipierDepuis(data)
  }
  charge.value = true
})

async function recharger() {
  const { data } = await api.GET('/api/v1/moi/profil-equipier')
  if (data) profil.value = data
}

async function photo(fichier: File) {
  erreurPhoto.value = ''
  if (!profil.value) {
    photoEnAttente.value = fichier // envoyee apres la creation du profil
    return
  }
  envoiPhoto.value = true
  const resultat = await envoyerPhoto(fichier)
  envoiPhoto.value = false
  if (resultat.ok) await recharger()
  else {
    erreurPhoto.value = resultat.erreur || t('profil.image_erreur')
    champImage.value?.annulerApercu()
  }
}

async function supprimerPhoto() {
  photoEnAttente.value = null
  if (profil.value?.photo_url) {
    await api.DELETE('/api/v1/moi/profil-equipier/photo')
    await recharger()
  }
}

async function enregistrer() {
  erreurs.value = {}
  enregistre.value = false
  envoi.value = true
  try {
    const corps = corpsEquipier(formulaire.value)
    const creation = !profil.value
    const { data, error } = creation
      ? await api.POST('/api/v1/moi/profil-equipier', { body: corps })
      : await api.PUT('/api/v1/moi/profil-equipier', { body: corps })
    if (!data) {
      erreurs.value = erreursDeChamps(error)
      return
    }
    profil.value = data
    formulaire.value = equipierDepuis(data)
    if (photoEnAttente.value) {
      await photo(photoEnAttente.value)
      photoEnAttente.value = null
    }
    enregistre.value = true
    const suite = destinationSure(route.query.next)
    if (creation && suite !== '/') await routeur.push(suite)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <ProgressSpinner v-if="!charge" class="mnr-chargement" />
  <section v-else class="mnr-page-profil">
    <h1>{{ profil ? t('profil.mon_profil') : t('profil.creer_profil') }}</h1>
    <p v-if="!profil">{{ t('profil.intro_creation') }}</p>
    <FormProfilEquipier
      v-model="formulaire"
      :erreurs="erreurs"
      :envoi="envoi"
      :libelle-envoi="profil ? t('commun.enregistrer') : t('profil.creer_profil')"
      @envoyer="enregistrer"
    >
      <template #image>
        <div class="mnr-champ">
          <span>{{ t('profil.champ.photo') }}</span>
          <ChampImage
            ref="champImage"
            :url="profil?.photo_url ?? null"
            :erreur="erreurPhoto"
            :envoi="envoiPhoto"
            @choisi="photo"
            @supprime="supprimerPhoto"
          />
        </div>
      </template>
    </FormProfilEquipier>
    <Message v-if="enregistre" severity="success" data-test="enregistre">
      {{ t('profil.enregistre') }}
    </Message>
  </section>
</template>

<style scoped>
.mnr-page-profil {
  max-width: 680px;
}
.mnr-page-profil > :deep(.p-message) {
  margin-top: 16px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
