<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

/** Adresse suspendue apres des bounces (fiche 3.5) : un code prouve qu'elle refonctionne. */
const { t } = useI18n()
const auth = useAuthStore()
const etape = ref<'bandeau' | 'code'>('bandeau')
const code = ref('')
const erreur = ref('')

async function demander() {
  await api.POST('/api/v1/moi/email/reactiver')
  etape.value = 'code'
}

async function confirmer() {
  erreur.value = ''
  const { response } = await api.POST('/api/v1/moi/email/reactiver/confirmer', {
    body: { code: code.value },
  })
  if (response.ok) await auth.chargerMoi()
  else erreur.value = t('commun.code_invalide')
}
</script>

<template>
  <Message
    v-if="auth.moi?.email_suspendu"
    severity="warn"
    :closable="false"
    data-test="adresse-suspendue"
  >
    <p class="mnr-texte">{{ t('adresse_suspendue.texte') }}</p>
    <Button
      v-if="etape === 'bandeau'"
      :label="t('adresse_suspendue.bouton')"
      size="small"
      @click="demander"
    />
    <form v-else class="mnr-code" @submit.prevent="confirmer">
      <label for="reactivation-code">{{ t('adresse_suspendue.code') }}</label>
      <InputText
        id="reactivation-code"
        v-model="code"
        inputmode="numeric"
        autocomplete="one-time-code"
      />
      <Button type="submit" :label="t('commun.valider')" size="small" />
      <small v-if="erreur" class="mnr-erreur">{{ erreur }}</small>
    </form>
  </Message>
</template>

<style scoped>
.mnr-texte {
  margin: 0 0 8px;
}
.mnr-code {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
</style>
