<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import BandeauAdresseSuspendue from '@/components/BandeauAdresseSuspendue.vue'

/**
 * « Mon espace » (fiche 2.7) : navigation laterale, onglets sur mobile. Entrees des taches
 * suivantes (suggestions 5.4, preferences 5.5) ajoutees a leur livraison.
 */
const { t } = useI18n()
const entrees = computed(() => [
  { to: '/moi/annonces', libelle: t('espace.annonces') },
  { to: '/moi/messages', libelle: t('espace.messages') },
  { to: '/moi/profil-equipier', libelle: t('espace.profil') },
  { to: '/moi/equipes', libelle: t('espace.equipes') },
  { to: '/mes-courses', libelle: t('espace.courses') },
  { to: '/compte', libelle: t('espace.compte') },
])
</script>

<template>
  <div class="mnr-espace">
    <nav class="mnr-nav-espace" :aria-label="t('espace.titre')" data-test="nav-espace">
      <RouterLink v-for="e in entrees" :key="e.to" :to="e.to">{{ e.libelle }}</RouterLink>
    </nav>
    <div class="mnr-contenu-espace">
      <BandeauAdresseSuspendue />
      <RouterView />
    </div>
  </div>
</template>

<style scoped>
.mnr-espace {
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}
.mnr-nav-espace {
  display: flex;
  flex-direction: column;
  gap: 2px;
  position: sticky;
  top: 16px;
}
.mnr-nav-espace a {
  padding: 8px 12px;
  border-radius: 8px;
  color: var(--mnr-texte);
  text-decoration: none;
}
.mnr-nav-espace a.router-link-active {
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-weight: 600;
}
@media (max-width: 767px) {
  .mnr-espace {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .mnr-nav-espace {
    position: static;
    flex-direction: row;
    overflow-x: auto;
    scrollbar-width: thin;
    border-bottom: 1px solid var(--mnr-bordure);
    padding-bottom: 4px;
  }
  .mnr-nav-espace a {
    white-space: nowrap;
  }
}
</style>
