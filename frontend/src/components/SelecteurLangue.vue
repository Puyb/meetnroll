<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { changerLangue, LANGUES, type Langue } from '@/i18n'

const { t, locale } = useI18n()

// Cles explicites (et non `langues.${langue}`) pour que le lint detecte les traductions manquantes.
const libelles = computed<Record<Langue, string>>(() => ({
  fr: t('langues.fr'),
  en: t('langues.en'),
}))

function choisir(evenement: Event) {
  void changerLangue((evenement.target as HTMLSelectElement).value as Langue)
}
</script>

<template>
  <label class="mnr-langue">
    <span class="mnr-visuellement-cache">{{ t('entete.langue') }}</span>
    <select :value="locale" data-test="selecteur-langue" @change="choisir">
      <option v-for="langue in LANGUES" :key="langue" :value="langue">
        {{ libelles[langue] }}
      </option>
    </select>
  </label>
</template>

<style scoped>
.mnr-visuellement-cache {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
select {
  font: inherit;
  padding: 4px 6px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 6px;
  background: var(--mnr-fond);
}
</style>
