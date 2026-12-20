<script setup lang="ts">
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

type TypeCible =
  'annonce_equipier' | 'annonce_equipe' | 'profil_equipier' | 'profil_equipe' | 'message'
type Motif = 'spam' | 'contenu_inapproprie' | 'faux_profil' | 'mineur' | 'autre'

/** Lien discret « Signaler » et sa boite de dialogue (fiche 4.2). */
const props = defineProps<{ type: TypeCible; id: number; libelle?: string }>()
const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()

const ouvert = ref(false)
const motif = ref<Motif | null>(null)
const commentaire = ref('')
const etat = ref<'formulaire' | 'merci' | 'erreur'>('formulaire')
const motifs = computed(() => [
  { valeur: 'spam', libelle: t('signalement.motif.spam') },
  { valeur: 'contenu_inapproprie', libelle: t('signalement.motif.contenu_inapproprie') },
  { valeur: 'faux_profil', libelle: t('signalement.motif.faux_profil') },
  { valeur: 'mineur', libelle: t('signalement.motif.mineur') },
  { valeur: 'autre', libelle: t('signalement.motif.autre') },
])

function ouvrir() {
  etat.value = 'formulaire'
  motif.value = null
  commentaire.value = ''
  ouvert.value = true
}

async function envoyer() {
  if (!motif.value) return
  const { response } = await api.POST('/api/v1/moderation/signalements', {
    body: {
      type_cible: props.type,
      id_cible: props.id,
      motif: motif.value,
      commentaire: commentaire.value,
    },
  })
  etat.value = response.ok ? 'merci' : 'erreur'
}
</script>

<template>
  <Button
    :label="libelle ?? t('signalement.signaler')"
    text
    size="small"
    severity="secondary"
    class="mnr-signaler"
    data-test="signaler"
    @click="ouvrir"
  />
  <Dialog
    v-model:visible="ouvert"
    modal
    :header="t('signalement.titre')"
    :style="{ width: '480px', maxWidth: 'calc(100vw - 16px)' }"
  >
    <template v-if="!auth.connecte">
      <p>{{ t('signalement.connexion') }}</p>
      <RouterLink :to="{ path: '/connexion', query: { next: route.fullPath } }">{{
        t('entete.connexion')
      }}</RouterLink>
    </template>
    <p v-else-if="etat === 'merci'" data-test="merci">{{ t('signalement.merci') }}</p>
    <p v-else-if="etat === 'erreur'" class="mnr-erreur">{{ t('signalement.erreur') }}</p>
    <form v-else class="mnr-form-signalement" @submit.prevent="envoyer">
      <div class="mnr-champ">
        <label for="signal-motif">{{ t('signalement.motif_libelle') }}</label>
        <Select
          v-model="motif"
          input-id="signal-motif"
          :options="motifs"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.choisir')"
        />
      </div>
      <div class="mnr-champ">
        <label for="signal-commentaire">{{ t('signalement.commentaire') }}</label>
        <Textarea
          id="signal-commentaire"
          v-model="commentaire"
          rows="3"
          maxlength="1000"
          auto-resize
        />
      </div>
      <Button
        type="submit"
        :label="t('signalement.envoyer')"
        :disabled="!motif"
        data-test="envoyer-signalement"
      />
    </form>
  </Dialog>
</template>

<style scoped>
.mnr-form-signalement {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: flex-start;
}
.mnr-form-signalement .mnr-champ,
.mnr-form-signalement :deep(.p-select),
.mnr-form-signalement :deep(textarea) {
  width: 100%;
}
</style>
