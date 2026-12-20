<script setup lang="ts">
import Message from 'primevue/message'
import { useI18n } from 'vue-i18n'

defineProps<{ uid: string; type: 'equipier' | 'equipe'; id: number; publique: boolean }>()
const { t } = useI18n()
</script>

<template>
  <div class="mnr-resultat" data-test="annonce-creee">
    <Message severity="success" :closable="false">
      {{ publique ? t('annonce.creee_publique') : t('annonce.creee_privee') }}
    </Message>
    <p class="mnr-liens">
      <RouterLink :to="`/courses/${uid}`">{{ t('en_preparation.retour_course') }}</RouterLink>
      <RouterLink :to="`/moi/annonces/${type}/${id}`">{{ t('annonce.modifier') }}</RouterLink>
    </p>
  </div>
</template>

<style scoped>
.mnr-liens {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
</style>
