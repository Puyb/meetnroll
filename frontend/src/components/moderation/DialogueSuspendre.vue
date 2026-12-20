<script setup lang="ts">
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Textarea from 'primevue/textarea'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'

/** Suspension d'une annonce par le proprietaire de la course (fiche 4.3). */
const props = defineProps<{ uid: string; type: 'equipier' | 'equipe'; id: number }>()
const emit = defineEmits<{ suspendue: [] }>()
const { t } = useI18n()
const ouvert = ref(false)
const motif = ref('')
const erreur = ref('')

async function suspendre() {
  erreur.value = ''
  const { response } = await api.POST('/api/v1/courses/{uid}/annonces/{type}/{id}/suspendre', {
    params: { path: { uid: props.uid, type: props.type, id: props.id } },
    body: { motif: motif.value },
  })
  if (response.ok) {
    ouvert.value = false
    emit('suspendue')
  } else erreur.value = t('moderation_course.suspendre_erreur')
}
</script>

<template>
  <Button
    :label="t('moderation_course.suspendre')"
    severity="danger"
    outlined
    size="small"
    data-test="suspendre"
    @click="ouvert = true"
  />
  <Dialog
    v-model:visible="ouvert"
    modal
    :header="t('moderation_course.suspendre')"
    :style="{ width: '480px', maxWidth: 'calc(100vw - 16px)' }"
  >
    <p>{{ t('moderation_course.suspendre_aide') }}</p>
    <div class="mnr-champ">
      <label for="suspendre-motif">{{ t('signalement.motif_libelle') }}</label>
      <Textarea
        id="suspendre-motif"
        v-model="motif"
        rows="3"
        maxlength="500"
        auto-resize
        data-test="motif"
      />
    </div>
    <small v-if="erreur" class="mnr-erreur">{{ erreur }}</small>
    <template #footer>
      <Button :label="t('commun.annuler')" text severity="secondary" @click="ouvert = false" />
      <Button
        :label="t('moderation_course.suspendre')"
        severity="danger"
        :disabled="!motif.trim()"
        data-test="confirmer-suspendre"
        @click="suspendre"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.mnr-champ :deep(textarea) {
  width: 100%;
}
</style>
