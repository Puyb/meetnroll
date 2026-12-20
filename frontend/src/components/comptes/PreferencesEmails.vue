<script setup lang="ts">
import Checkbox from 'primevue/checkbox'
import RadioButton from 'primevue/radiobutton'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'

/**
 * Section « E-mails » du compte : frequence des suggestions (fiche 5.5) et e-mail « la nouvelle
 * edition est en ligne » (fiche 8.4).
 */
type Frequence = 'jamais' | 'hebdomadaire' | 'quotidienne'

const { t } = useI18n()
const frequence = ref<Frequence | null>(null)
const retourCourse = ref(true)
const enregistre = ref(false)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/comptes/preferences')
  if (data) {
    frequence.value = data.frequence_suggestions as Frequence
    retourCourse.value = data.emails_retour_course
  }
})

async function basculerRetour(valeur: boolean) {
  enregistre.value = false
  const { data } = await api.PATCH('/api/v1/comptes/preferences', {
    body: { emails_retour_course: valeur },
  })
  if (data) {
    retourCourse.value = data.emails_retour_course
    enregistre.value = true
  }
}

async function choisir(valeur: Frequence) {
  enregistre.value = false
  const { data } = await api.PATCH('/api/v1/comptes/preferences', {
    body: { frequence_suggestions: valeur },
  })
  if (data) {
    frequence.value = data.frequence_suggestions as Frequence
    enregistre.value = true
  }
}

const options: Frequence[] = ['quotidienne', 'hebdomadaire', 'jamais']
const libelles = (f: Frequence) =>
  ({
    quotidienne: t('preferences.quotidienne'),
    hebdomadaire: t('preferences.hebdomadaire'),
    jamais: t('preferences.jamais'),
  })[f]
</script>

<template>
  <div id="emails" class="mnr-preferences" data-test="preferences-emails">
    <h2>{{ t('preferences.titre') }}</h2>
    <fieldset>
      <legend>{{ t('preferences.suggestions') }}</legend>
      <div v-for="f in options" :key="f" class="mnr-option">
        <RadioButton
          :model-value="frequence"
          :input-id="`freq-${f}`"
          name="frequence"
          :value="f"
          :data-test="`frequence-${f}`"
          @update:model-value="choisir(f)"
        />
        <label :for="`freq-${f}`">{{ libelles(f) }}</label>
      </div>
    </fieldset>
    <small class="mnr-aide">{{ t('preferences.aide') }}</small>
    <label class="mnr-option mnr-retour">
      <Checkbox
        :model-value="retourCourse"
        binary
        input-id="pref-retour"
        data-test="retour-course"
        @update:model-value="basculerRetour"
      />
      <span>{{ t('preferences.retour_course') }}</span>
    </label>
    <p v-if="enregistre" role="status" class="mnr-ok" data-test="preferences-enregistrees">
      {{ t('preferences.enregistre') }}
    </p>
  </div>
</template>

<style scoped>
fieldset {
  border: 0;
  padding: 0;
  margin: 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
legend {
  margin-bottom: 8px;
}
.mnr-option {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mnr-aide {
  display: block;
  margin-top: 8px;
  color: var(--mnr-texte-doux);
}
.mnr-retour {
  margin-top: 16px;
}
.mnr-ok {
  color: var(--p-green-700);
}
</style>
