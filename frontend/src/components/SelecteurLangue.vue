<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { drapeau } from '@/drapeaux'
import { changerLangue, LANGUES, nomNatif } from '@/i18n'

/** Drapeaux des langues autres que la langue courante (Q31). */
const { t, locale } = useI18n()
const autres = computed(() => LANGUES.filter((langue) => langue !== locale.value))
</script>

<template>
  <div class="mnr-langue" role="group" :aria-label="t('entete.langue')" data-test="selecteur-langue">
    <button
      v-for="langue in autres"
      :key="langue"
      type="button"
      :lang="langue"
      :title="nomNatif(langue)"
      :data-langue="langue"
      @click="changerLangue(langue)"
    >
      <img :src="drapeau(langue)!" :alt="nomNatif(langue)" />
    </button>
  </div>
</template>

<style scoped>
.mnr-langue {
  display: flex;
  align-items: center;
  gap: 6px;
}
button {
  display: inline-flex;
  padding: 2px;
  border: 1px solid transparent;
  border-radius: 3px;
  background: none;
  cursor: pointer;
  opacity: 0.85;
}
button:hover,
button:focus-visible {
  border-color: var(--mnr-navigation-actif);
  opacity: 1;
}
img {
  display: block;
  width: 24px;
  height: 18px;
  object-fit: cover;
}
</style>
