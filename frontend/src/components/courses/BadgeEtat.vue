<script setup lang="ts">
import Tag from 'primevue/tag'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { EtatAffiche } from '@/courses/types'

const props = defineProps<{ etat: EtatAffiche }>()
const { t } = useI18n()

const badge = computed(() => {
  switch (props.etat) {
    case 'en_attente_activation':
      return { libelle: t('gestion.etat.en_attente_activation'), severite: 'warn' }
    case 'activee_non_publiee':
      return { libelle: t('gestion.etat.activee_non_publiee'), severite: 'info' }
    case 'publiee':
      return { libelle: t('gestion.etat.publiee'), severite: 'success' }
    case 'close':
      return { libelle: t('gestion.etat.close'), severite: 'secondary' }
    default:
      return { libelle: t('gestion.etat.terminee'), severite: 'contrast' }
  }
})
</script>

<template>
  <Tag :value="badge.libelle" :severity="badge.severite" data-test="badge-etat" />
</template>
