<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ nom: string; logo: string | null; taille?: number }>()

// Visuel par defaut : initiales de la course, en attendant un logo.
const initiales = computed(() =>
  props.nom
    .split(/[\s-]+/)
    .filter((mot) => /^[\p{L}\p{N}]/u.test(mot))
    .slice(0, 2)
    .map((mot) => mot[0]!.toUpperCase())
    .join(''),
)
</script>

<template>
  <img
    v-if="logo"
    :src="logo"
    alt=""
    class="mnr-logo"
    :style="{ width: `${taille ?? 72}px`, height: `${taille ?? 72}px` }"
  />
  <div
    v-else
    class="mnr-logo mnr-logo-defaut"
    aria-hidden="true"
    :style="{ width: `${taille ?? 72}px`, height: `${taille ?? 72}px` }"
  >
    {{ initiales }}
  </div>
</template>

<style scoped>
.mnr-logo {
  flex: none;
  border-radius: 8px;
  object-fit: contain;
  background: #fff;
}
.mnr-logo-defaut {
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--p-primary-100);
  color: var(--p-primary-800);
  font-weight: 700;
  font-size: 1.4rem;
}
</style>
