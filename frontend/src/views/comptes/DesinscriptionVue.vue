<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'

/**
 * Lien « Ne plus recevoir ces e-mails » d'un digest (fiche 5.5). Un simple affichage ne
 * desinscrit jamais (antivirus, apercus) : il faut confirmer.
 */
const { t } = useI18n()
const route = useRoute()
const etat = ref<'attente' | 'ok' | 'invalide'>('attente')

async function confirmer() {
  const { response } = await api.POST('/api/v1/comptes/desinscription/{jeton}', {
    params: { path: { jeton: String(route.params.jeton) } },
  })
  etat.value = response.ok ? 'ok' : 'invalide'
}
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('desinscription.titre') }}</h1>
    <template v-if="etat === 'attente'">
      <p>{{ t('desinscription.explication') }}</p>
      <Button
        :label="t('desinscription.confirmer')"
        data-test="confirmer-desinscription"
        @click="confirmer"
      />
    </template>
    <Message v-else-if="etat === 'ok'" severity="success" data-test="desinscrit">
      {{ t('desinscription.ok') }}
    </Message>
    <Message v-else severity="error" data-test="lien-invalide">
      {{ t('desinscription.invalide') }}
      <RouterLink to="/compte#emails">{{ t('desinscription.compte') }}</RouterLink>
    </Message>
  </section>
</template>
