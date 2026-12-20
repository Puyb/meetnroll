<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { rendre, type PageLegale } from '@/legal/pages'

const { t, locale } = useI18n()
const route = useRoute()
const page = computed(() => rendre(route.meta.pageLegale as PageLegale, locale.value))
</script>

<template>
  <article class="mnr-legal" data-test="page-legale">
    <!-- Markdown du depot, compile sans HTML brut (markdown-it html:false) -->
    <!-- eslint-disable-next-line vue/no-v-html -->
    <div v-html="page.html"></div>
    <p class="mnr-doux">{{ t('legal.mise_a_jour', { date: page.miseAJour }) }}</p>
  </article>
</template>

<style scoped>
.mnr-legal {
  max-width: 760px;
}
.mnr-legal :deep(blockquote) {
  margin: 0;
  padding: 8px 14px;
  border-left: 4px solid #f79009;
  background: #fffaeb;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
</style>
