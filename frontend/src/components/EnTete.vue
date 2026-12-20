<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useMessagerieStore } from '@/stores/messagerie'
import SelecteurLangue from './SelecteurLangue.vue'

const { t } = useI18n()
const auth = useAuthStore()
const messagerie = useMessagerieStore()
const route = useRoute()

// Badge des non-lus : interrogation periodique quand connecte, et a chaque changement de route.
watch(
  () => auth.connecte,
  (connecte) => (connecte ? messagerie.demarrer() : messagerie.arreter()),
  { immediate: true },
)
watch(
  () => route.fullPath,
  () => {
    if (auth.connecte) void messagerie.rafraichir()
  },
)
</script>

<template>
  <header class="mnr-entete">
    <div class="mnr-conteneur mnr-entete-contenu">
      <RouterLink to="/" class="mnr-marque" :aria-label="t('entete.accueil')">
        Meet and Roll
      </RouterLink>
      <nav class="mnr-navigation">
        <RouterLink
          v-if="auth.connecte"
          to="/moi/messages"
          class="mnr-connexion"
          data-test="mes-messages"
        >
          {{ t('entete.messages') }}
          <span v-if="messagerie.nonLus" class="mnr-badge" data-test="badge-non-lus">{{
            messagerie.nonLus
          }}</span>
        </RouterLink>
        <RouterLink v-if="auth.connecte" to="/moi" class="mnr-connexion" data-test="mon-espace">
          {{ t('entete.mon_espace') }}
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
/* Barre de navigation sombre, comme celle d'enduroller (Bootstrap 3, navbar-inverse) */
.mnr-entete {
  background: var(--mnr-navigation-fond);
  border-bottom: 1px solid var(--mnr-navigation-bordure);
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
  color: var(--mnr-navigation-actif);
  text-decoration: none;
}
.mnr-navigation {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 16px;
}
.mnr-navigation a {
  white-space: nowrap;
}
.mnr-connexion {
  color: var(--mnr-navigation-texte);
  text-decoration: none;
}
.mnr-connexion:hover,
.mnr-connexion:focus-visible {
  color: var(--mnr-navigation-actif);
}
.mnr-badge {
  display: inline-block;
  min-width: 18px;
  margin-left: 4px;
  padding: 0 5px;
  border-radius: 9px;
  background: #d9534f;
  color: #fff;
  font-size: 0.75rem;
  text-align: center;
}
</style>
