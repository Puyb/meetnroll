<script setup lang="ts">
import Button from 'primevue/button'
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'

/**
 * Apercu, choix et suppression d'une image. Le parent fait l'envoi (immediatement, ou apres la
 * creation du profil) : ce composant emet seulement le fichier choisi.
 */
const props = defineProps<{ url: string | null; erreur?: string; envoi?: boolean }>()
const emit = defineEmits<{ choisi: [fichier: File]; supprime: [] }>()
const { t } = useI18n()

const champ = ref<HTMLInputElement | null>(null)
const locale = ref<string | null>(null)
const apercu = computed(() => locale.value ?? props.url)

function choisir(evenement: Event) {
  const fichier = (evenement.target as HTMLInputElement).files?.[0]
  if (!fichier) return
  if (locale.value) URL.revokeObjectURL(locale.value)
  locale.value = typeof URL.createObjectURL === 'function' ? URL.createObjectURL(fichier) : null
  emit('choisi', fichier)
  if (champ.value) champ.value.value = ''
}

function supprimer() {
  if (locale.value) URL.revokeObjectURL(locale.value)
  locale.value = null
  emit('supprime')
}

/** Le parent rappelle cette methode si l'envoi echoue (l'apercu local est retire). */
function annulerApercu() {
  if (locale.value) URL.revokeObjectURL(locale.value)
  locale.value = null
}
defineExpose({ annulerApercu })

onBeforeUnmount(() => {
  if (locale.value) URL.revokeObjectURL(locale.value)
})
</script>

<template>
  <div class="mnr-image">
    <img v-if="apercu" :src="apercu" alt="" class="mnr-apercu" data-test="apercu" />
    <div v-else class="mnr-apercu mnr-vide" aria-hidden="true"></div>
    <div class="mnr-actions">
      <input
        ref="champ"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        class="mnr-cache"
        data-test="fichier-image"
        @change="choisir"
      />
      <Button
        :label="apercu ? t('profil.image_changer') : t('profil.image_ajouter')"
        severity="secondary"
        outlined
        :loading="envoi"
        @click="champ?.click()"
      />
      <Button
        v-if="apercu"
        :label="t('profil.image_supprimer')"
        severity="danger"
        text
        @click="supprimer"
      />
      <small class="mnr-aide">{{ t('profil.image_aide') }}</small>
      <small v-if="erreur" class="mnr-erreur">{{ erreur }}</small>
    </div>
  </div>
</template>

<style scoped>
.mnr-image {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
}
.mnr-apercu {
  width: 96px;
  height: 96px;
  border-radius: 12px;
  object-fit: cover;
}
.mnr-vide {
  background: var(--p-primary-50);
  border: 1px dashed var(--p-primary-200);
}
.mnr-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
}
.mnr-cache {
  display: none;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
</style>
