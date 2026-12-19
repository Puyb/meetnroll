<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

// Place reservee aux ecrans des taches suivantes (listes 2.5, formulaires d'annonce 2.4).
const { t } = useI18n()
const route = useRoute()
</script>

<template>
  <section data-test="en-preparation">
    <h1>{{ t('en_preparation.titre') }}</h1>
    <p>{{ t('en_preparation.texte') }}</p>
    <RouterLink v-if="route.params.uid" :to="`/courses/${route.params.uid}`">
      {{ t('en_preparation.retour_course') }}
    </RouterLink>
    <RouterLink v-else to="/">{{ t('introuvable.retour') }}</RouterLink>
  </section>
</template>
