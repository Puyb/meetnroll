<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import SelecteurLangue from './SelecteurLangue.vue'

const { t } = useI18n()
const auth = useAuthStore()
</script>

<template>
  <header class="mnr-entete">
    <div class="mnr-conteneur mnr-entete-contenu">
      <RouterLink to="/" class="mnr-marque" :aria-label="t('entete.accueil')">
        Meet and Roll
      </RouterLink>
      <nav class="mnr-navigation">
        <!-- Liens « Mon espace » et « Mes messages » ajoutés avec leurs tâches -->
        <RouterLink
          v-if="auth.connecte"
          to="/mes-courses"
          class="mnr-connexion"
          data-test="mes-courses"
        >
          {{ t('entete.mes_courses') }}
        </RouterLink>
        <RouterLink v-if="auth.connecte" to="/compte" class="mnr-connexion" data-test="mon-compte">
          {{ t('entete.mon_compte') }}
        </RouterLink>
        <RouterLink v-else to="/connexion" class="mnr-connexion" data-test="connexion">
          {{ t('entete.connexion') }}
        </RouterLink>
        <SelecteurLangue />
      </nav>
    </div>
  </header>
</template>

<style scoped>
.mnr-entete {
  border-bottom: 1px solid var(--mnr-bordure);
}
.mnr-entete-contenu {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 56px;
  flex-wrap: wrap;
}
.mnr-marque {
  font-weight: 700;
  font-size: 1.2rem;
  color: var(--mnr-texte);
  text-decoration: none;
}
.mnr-navigation {
  display: flex;
  align-items: center;
  gap: 12px;
}
.mnr-connexion {
  color: var(--p-primary-color);
}
</style>
