<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

/** Nouvelle version des CGU (fiche 4.4) : acceptation demandee sans bloquer la consultation. */
const { t } = useI18n()
const auth = useAuthStore()

async function accepter() {
  const { data } = await api.POST('/api/v1/moi/cgu')
  if (data) auth.moi = data
}
</script>

<template>
  <Message
    v-if="auth.moi?.cgu_a_accepter"
    severity="info"
    :closable="false"
    class="mnr-bandeau-cgu"
    data-test="bandeau-cgu"
  >
    <i18n-t keypath="legal.nouvelle_version" tag="span">
      <template #cgu
        ><RouterLink to="/cgu">{{ t('pied.cgu') }}</RouterLink></template
      >
      <template #confidentialite
        ><RouterLink to="/confidentialite">{{ t('legal.politique') }}</RouterLink></template
      >
    </i18n-t>
    <Button
      :label="t('legal.accepter')"
      size="small"
      class="mnr-accepter"
      data-test="accepter-cgu"
      @click="accepter"
    />
  </Message>
</template>

<style scoped>
.mnr-bandeau-cgu {
  margin-bottom: 16px;
}
.mnr-accepter {
  margin-left: 8px;
}
</style>
