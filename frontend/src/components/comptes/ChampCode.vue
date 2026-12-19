<script setup lang="ts">
import InputText from 'primevue/inputtext'
import { useI18n } from 'vue-i18n'

defineProps<{ erreur?: string }>()
const code = defineModel<string>({ required: true })
const { t } = useI18n()
</script>

<template>
  <div class="mnr-champ">
    <label for="code">{{ t('commun.code') }}</label>
    <InputText
      id="code"
      v-model="code"
      autocomplete="one-time-code"
      autocapitalize="characters"
      spellcheck="false"
      data-test="code"
      :invalid="!!erreur"
    />
    <small v-if="erreur" class="mnr-erreur">{{ erreur }}</small>
  </div>
</template>
