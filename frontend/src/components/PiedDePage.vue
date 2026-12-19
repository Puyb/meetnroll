<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <footer class="mnr-pied">
    <div class="mnr-conteneur mnr-pied-contenu">
      <p data-test="propose-par">{{ t('site.propose_par') }}</p>
      <nav class="mnr-liens-legaux">
        <RouterLink to="/confidentialite">{{ t('pied.confidentialite') }}</RouterLink>
        <RouterLink to="/cgu">{{ t('pied.cgu') }}</RouterLink>
        <RouterLink to="/mentions-legales">{{ t('pied.mentions_legales') }}</RouterLink>
      </nav>
    </div>
  </footer>
</template>

<style scoped>
.mnr-pied {
  border-top: 1px solid var(--mnr-bordure);
  color: var(--mnr-texte-doux);
  font-size: 0.9rem;
}
.mnr-pied-contenu {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  padding-top: 16px;
  padding-bottom: 16px;
}
.mnr-pied-contenu p {
  margin: 0;
}
.mnr-liens-legaux {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
.mnr-liens-legaux a {
  color: inherit;
}
</style>
