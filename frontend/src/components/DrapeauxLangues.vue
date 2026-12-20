<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { nomLangue } from '@/annonces/affichage'
import { drapeau } from '@/drapeaux'

/** Langues parlees d'une annonce, en drapeaux (Q31) ; le nom de la langue sert d'alternative. */
defineProps<{ codes: string[] }>()
const { locale } = useI18n()
</script>

<template>
  <span class="mnr-drapeaux" data-test="drapeaux-langues">
    <template v-for="code in codes" :key="code">
      <img
        v-if="drapeau(code)"
        :src="drapeau(code)!"
        :alt="nomLangue(code, locale)"
        :title="nomLangue(code, locale)"
        :data-langue="code"
        class="mnr-drapeau"
      />
      <abbr v-else :title="nomLangue(code, locale)" :data-langue="code" class="mnr-sans-drapeau">
        {{ code.toUpperCase() }}
      </abbr>
    </template>
  </span>
</template>

<style scoped>
.mnr-drapeaux {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  vertical-align: middle;
}
.mnr-drapeau {
  width: 24px;
  height: 18px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 2px;
  object-fit: cover;
}
.mnr-sans-drapeau {
  font-size: 0.8rem;
  text-decoration: none;
}
</style>
