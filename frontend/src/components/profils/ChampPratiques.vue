<script setup lang="ts">
import Checkbox from 'primevue/checkbox'
import { useReferentielsStore } from '@/stores/referentiels'

defineProps<{ prefixe: string }>()
const pratiques = defineModel<string[]>({ required: true })
const referentiels = useReferentielsStore()
</script>

<template>
  <div class="mnr-cases">
    <label v-for="choix in referentiels.donnees?.pratiques ?? []" :key="choix.valeur">
      <Checkbox
        v-model="pratiques"
        :value="choix.valeur"
        :input-id="`${prefixe}-${choix.valeur}`"
      />
      {{ choix.libelle }}
    </label>
  </div>
</template>

<style scoped>
.mnr-cases {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
}
.mnr-cases label {
  display: flex;
  align-items: center;
  gap: 6px;
}
</style>
