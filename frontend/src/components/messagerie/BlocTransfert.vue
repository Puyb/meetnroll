<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { formaterDate } from '@/courses/format'

/**
 * Transfert des informations de l'equipier vers enduroller (fiche 7.5), avec son accord. Nom et
 * prenom ne sont pas enregistres dans le profil. Masque si l'integration n'est pas active.
 */
type Etat = components['schemas']['EtatTransfertOut']

const props = defineProps<{ conversation: number }>()
const emit = defineEmits<{ transmis: [] }>()
const { t, locale } = useI18n()
const etat = ref<Etat | null>(null)
const ouvert = ref(false)
const nom = ref('')
const prenom = ref('')
const consentement = ref(false)
const erreur = ref('')
const envoi = ref(false)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/integration/conversations/{id}/transfert', {
    params: { path: { id: props.conversation } },
  })
  etat.value = data ?? null
})

async function transmettre() {
  erreur.value = ''
  if (!nom.value.trim() || !prenom.value.trim()) {
    erreur.value = t('transfert.nom_requis')
    return
  }
  envoi.value = true
  try {
    const { data } = await api.POST('/api/v1/integration/conversations/{id}/transfert', {
      params: { path: { id: props.conversation } },
      body: { nom: nom.value, prenom: prenom.value, consentement: consentement.value },
    })
    if (data) {
      etat.value = data
      ouvert.value = false
      emit('transmis')
    } else erreur.value = t('transfert.erreur')
  } finally {
    envoi.value = false
  }
}

async function revoquer() {
  const { data } = await api.POST('/api/v1/integration/conversations/{id}/transfert/revoquer', {
    params: { path: { id: props.conversation } },
  })
  if (data) etat.value = data
}
</script>

<template>
  <div v-if="etat?.possible" class="mnr-transfert" data-test="transfert">
    <template v-if="etat.transfert?.etat === 'actif'">
      <p data-test="transfert-actif">
        {{
          t('transfert.actif', {
            equipe: etat.equipe,
            date: formaterDate(etat.transfert.expire_le.slice(0, 10), locale),
          })
        }}
      </p>
      <Button
        :label="t('transfert.revoquer')"
        severity="secondary"
        size="small"
        text
        data-test="revoquer"
        @click="revoquer"
      />
    </template>
    <template v-else>
      <p v-if="etat.transfert?.etat === 'consomme'" class="mnr-doux" data-test="transfert-consomme">
        {{ t('transfert.consomme', { equipe: etat.equipe }) }}
      </p>
      <Button
        v-if="!ouvert"
        :label="t('transfert.ouvrir')"
        size="small"
        outlined
        data-test="ouvrir-transfert"
        @click="ouvert = true"
      />
      <form v-else novalidate data-test="form-transfert" @submit.prevent="transmettre">
        <Message severity="info" :closable="false">
          {{ t('transfert.rappel', { equipe: etat.equipe, course: etat.course }) }}
        </Message>
        <div class="mnr-ligne">
          <div class="mnr-champ">
            <label for="tr-prenom">{{ t('transfert.prenom') }}</label>
            <InputText id="tr-prenom" v-model="prenom" autocomplete="given-name" />
          </div>
          <div class="mnr-champ">
            <label for="tr-nom">{{ t('transfert.nom') }}</label>
            <InputText id="tr-nom" v-model="nom" autocomplete="family-name" />
          </div>
        </div>
        <label class="mnr-consentement">
          <Checkbox v-model="consentement" binary data-test="consentement" />
          <span>{{ t('transfert.consentement', { equipe: etat.equipe }) }}</span>
        </label>
        <p v-if="erreur" class="mnr-erreur" data-test="erreur-transfert">{{ erreur }}</p>
        <Button
          type="submit"
          :label="t('transfert.transmettre')"
          :disabled="!consentement"
          :loading="envoi"
          data-test="transmettre"
        />
      </form>
    </template>
  </div>
</template>

<style scoped>
.mnr-transfert form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 8px;
}
.mnr-ligne {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}
.mnr-champ {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.mnr-consentement {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}
.mnr-transfert form > .p-button {
  align-self: flex-start;
}
</style>
