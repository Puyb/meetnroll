<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// Accueil provisoire : la liste des courses arrive avec la tache 1.5.
const { t } = useI18n()
</script>

<template>
  <section>
    <h1>{{ t('accueil.titre') }}</h1>
    <p>{{ t('site.slogan') }}</p>
    <p>{{ t('accueil.texte') }}</p>
  </section>
</template>
