<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import ChampImage from '@/components/profils/ChampImage.vue'
import FormProfilEquipe from '@/components/profils/FormProfilEquipe.vue'
import { destinationSure } from '@/navigation'
import { envoyerLogoEquipe } from '@/profils/images'
import {
  corpsEquipe,
  equipeDepuis,
  equipeVide,
  type EquipeProprietaire,
  type FormulaireEquipe,
} from '@/profils/types'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()

const id = computed(() => (route.params.id ? Number(route.params.id) : null))
const equipe = ref<EquipeProprietaire | null>(null)
const charge = ref(false)
const introuvable = ref(false)
const formulaire = ref<FormulaireEquipe>(equipeVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const enregistre = ref(false)
const logoEnAttente = ref<File | null>(null)
const erreurLogo = ref('')
const envoiLogo = ref(false)
const champImage = ref<InstanceType<typeof ChampImage> | null>(null)

async function charger() {
  charge.value = false
  introuvable.value = false
  if (id.value === null) {
    equipe.value = null
    formulaire.value = equipeVide()
  } else {
    const { data } = await api.GET('/api/v1/moi/equipes/{id}', {
      params: { path: { id: id.value } },
    })
    if (data) {
      equipe.value = data
      formulaire.value = equipeDepuis(data)
    } else introuvable.value = true
  }
  charge.value = true
}
watch(id, charger, { immediate: true })

async function logo(fichier: File) {
  erreurLogo.value = ''
  if (!equipe.value) {
    logoEnAttente.value = fichier
    return
  }
  envoiLogo.value = true
  const resultat = await envoyerLogoEquipe(equipe.value.id, fichier)
  envoiLogo.value = false
  if (resultat.ok) {
    const { data } = await api.GET('/api/v1/moi/equipes/{id}', {
      params: { path: { id: equipe.value.id } },
    })
    if (data) equipe.value = data
  } else {
    erreurLogo.value = resultat.erreur || t('profil.image_erreur')
    champImage.value?.annulerApercu()
  }
}

async function supprimerLogo() {
  logoEnAttente.value = null
  if (equipe.value?.logo_url) {
    await api.DELETE('/api/v1/moi/equipes/{id}/logo', { params: { path: { id: equipe.value.id } } })
    equipe.value = { ...equipe.value, logo_url: null }
  }
}

async function enregistrer() {
  erreurs.value = {}
  enregistre.value = false
  envoi.value = true
  try {
    const corps = corpsEquipe(formulaire.value)
    const { data, error } = equipe.value
      ? await api.PUT('/api/v1/moi/equipes/{id}', {
          params: { path: { id: equipe.value.id } },
          body: corps,
        })
      : await api.POST('/api/v1/moi/equipes', { body: corps })
    if (!data) {
      erreurs.value = erreursDeChamps(error)
      return
    }
    const creation = !equipe.value
    equipe.value = data
    if (logoEnAttente.value) {
      await logo(logoEnAttente.value)
      logoEnAttente.value = null
    }
    enregistre.value = true
    if (creation) {
      const suite = destinationSure(route.query.next, '')
      if (suite) await routeur.push({ path: suite, query: { equipe: String(data.id) } })
      else await routeur.replace(`/moi/equipes/${data.id}`)
    }
  } finally {
    envoi.value = false
  }
}

async function supprimer() {
  if (
    !equipe.value ||
    !window.confirm(t('profil.confirmer_suppression', { nom: equipe.value.nom }))
  )
    return
  await api.DELETE('/api/v1/moi/equipes/{id}', { params: { path: { id: equipe.value.id } } })
  await routeur.push('/moi/equipes')
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!charge" class="mnr-chargement" />
  <section v-else class="mnr-page-profil">
    <p>
      <RouterLink to="/moi/equipes">
        {{ t('commun.retour_vers', { page: t('profil.mes_equipes') }) }}
      </RouterLink>
    </p>
    <h1>{{ equipe ? equipe.nom : t('profil.nouvelle_equipe') }}</h1>
    <FormProfilEquipe
      v-model="formulaire"
      :erreurs="erreurs"
      :envoi="envoi"
      :libelle-envoi="equipe ? t('commun.enregistrer') : t('profil.creer_equipe')"
      @envoyer="enregistrer"
    >
      <template #image>
        <div class="mnr-champ">
          <span>{{ t('profil.champ.logo') }}</span>
          <ChampImage
            ref="champImage"
            :url="equipe?.logo_url ?? null"
            :erreur="erreurLogo"
            :envoi="envoiLogo"
            @choisi="logo"
            @supprime="supprimerLogo"
          />
        </div>
      </template>
    </FormProfilEquipe>
    <Message v-if="enregistre" severity="success" data-test="enregistre">
      {{ t('profil.enregistre') }}
    </Message>
    <div v-if="equipe" class="mnr-danger">
      <Button
        :label="t('profil.supprimer_equipe')"
        severity="danger"
        outlined
        data-test="supprimer-equipe"
        @click="supprimer"
      />
      <small>{{ t('profil.aide_suppression') }}</small>
    </div>
  </section>
</template>

<style scoped>
.mnr-page-profil {
  max-width: 680px;
}
.mnr-page-profil > :deep(.p-message) {
  margin-top: 16px;
}
.mnr-danger {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  margin-top: 32px;
  padding-top: 16px;
  border-top: 1px solid var(--mnr-bordure);
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
