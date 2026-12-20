<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { nomPays } from '@/courses/format'
import { CODES_PAYS } from '@/courses/outils'
import type { FormulaireEquipe } from '@/profils/types'
import { useReferentielsStore } from '@/stores/referentiels'
import ChampImage from './ChampImage.vue'
import ChampLangues from './ChampLangues.vue'
import ChampPratiques from './ChampPratiques.vue'

/** Profil d'equipe (fiche 2.3) : public, sauf le compte du responsable et son e-mail. */
defineProps<{
  erreurs: Record<string, string>
  integre?: boolean
  envoi?: boolean
  libelleEnvoi?: string
  erreurImage?: string
}>()
const formulaire = defineModel<FormulaireEquipe>({ required: true })
/** Image choisie avant la creation du profil (envoyee par le parent ensuite). */
const image = defineModel<File | null>('image', { default: null })
const emit = defineEmits<{ envoyer: [] }>()
const { t, locale } = useI18n()
const referentiels = useReferentielsStore()
onMounted(() => void referentiels.charger())

const pays = computed(() =>
  CODES_PAYS.map((code) => ({ code, nom: nomPays(code, locale.value) })).sort((a, b) =>
    a.nom.localeCompare(b.nom, locale.value),
  ),
)
</script>

<template>
  <component
    :is="integre ? 'div' : 'form'"
    class="mnr-form-profil"
    novalidate
    data-test="form-equipe"
    @submit.prevent="emit('envoyer')"
  >
    <Message severity="info" :closable="false">{{ t('profil.equipe_public') }}</Message>
    <fieldset>
      <legend>{{ t('profil.obligatoire') }}</legend>
      <div class="mnr-champ">
        <label for="ep-nom">{{ t('profil.champ.nom_equipe') }}</label>
        <InputText
          id="ep-nom"
          v-model="formulaire.nom"
          data-test="nom-equipe"
          :invalid="!!erreurs.nom"
        />
        <small v-if="erreurs.nom" class="mnr-erreur">{{ erreurs.nom }}</small>
      </div>
      <div class="mnr-champ">
        <label for="ep-pays">{{ t('profil.champ.pays') }}</label>
        <Select
          v-model="formulaire.pays"
          input-id="ep-pays"
          :options="pays"
          option-label="nom"
          option-value="code"
          filter
          :invalid="!!erreurs.pays"
        />
        <small v-if="erreurs.pays" class="mnr-erreur">{{ erreurs.pays }}</small>
      </div>
      <div class="mnr-champ">
        <label for="ep-langues">{{ t('profil.champ.langues_acceptees') }}</label>
        <ChampLangues
          v-model="formulaire.langues_acceptees"
          input-id="ep-langues"
          :invalide="!!erreurs.langues_acceptees"
        />
        <small v-if="erreurs.langues_acceptees" class="mnr-erreur">
          {{ erreurs.langues_acceptees }}
        </small>
      </div>
      <div class="mnr-champ">
        <span class="mnr-libelle">{{ t('profil.champ.pratiques') }}</span>
        <ChampPratiques v-model="formulaire.pratiques" prefixe="ep-pratique" />
        <small v-if="erreurs.pratiques" class="mnr-erreur">{{ erreurs.pratiques }}</small>
      </div>
      <div class="mnr-champ">
        <label for="ep-niveau">{{ t('profil.champ.niveau') }}</label>
        <Select
          v-model="formulaire.niveau"
          input-id="ep-niveau"
          :options="referentiels.donnees?.niveaux ?? []"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.choisir')"
          :invalid="!!erreurs.niveau"
        />
        <small v-if="erreurs.niveau" class="mnr-erreur">{{ erreurs.niveau }}</small>
      </div>
    </fieldset>
    <fieldset>
      <legend>{{ t('profil.facultatif') }}</legend>
      <div class="mnr-champ">
        <label for="ep-capitaine">{{ t('profil.champ.nom_capitaine') }}</label>
        <InputText id="ep-capitaine" v-model="formulaire.nom_capitaine_public" />
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="ep-ville">{{ t('profil.champ.ville') }}</label>
          <InputText id="ep-ville" v-model="formulaire.ville" />
        </div>
        <div class="mnr-champ">
          <label for="ep-region">{{ t('profil.champ.region') }}</label>
          <InputText id="ep-region" v-model="formulaire.region" />
        </div>
      </div>
      <div class="mnr-champ">
        <label for="ep-site">{{ t('profil.champ.site_web') }}</label>
        <InputText
          id="ep-site"
          v-model="formulaire.site_web"
          type="url"
          placeholder="https://"
          :invalid="!!erreurs.site_web"
        />
        <small v-if="erreurs.site_web" class="mnr-erreur">{{ erreurs.site_web }}</small>
      </div>
      <div class="mnr-champ">
        <label for="ep-experience">{{ t('profil.champ.experience') }}</label>
        <Select
          v-model="formulaire.experience_endurance"
          input-id="ep-experience"
          :options="referentiels.donnees?.experiences ?? []"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.non_renseigne')"
          show-clear
        />
      </div>
      <div class="mnr-champ">
        <label for="ep-courses">{{ t('profil.champ.courses_passees') }}</label>
        <Textarea id="ep-courses" v-model="formulaire.courses_passees" rows="2" auto-resize />
      </div>
      <div class="mnr-champ">
        <label for="ep-presentation">{{ t('profil.champ.presentation') }}</label>
        <Textarea id="ep-presentation" v-model="formulaire.presentation" rows="4" auto-resize />
      </div>
      <slot name="image">
        <div class="mnr-champ" data-test="champ-image">
          <span class="mnr-libelle">{{ t('profil.champ.logo') }}</span>
          <ChampImage
            :url="null"
            :erreur="erreurImage"
            @choisi="image = $event"
            @supprime="image = null"
          />
        </div>
      </slot>
    </fieldset>
    <p v-if="erreurs.__all__" class="mnr-erreur">{{ erreurs.__all__ }}</p>
    <Button
      v-if="!integre"
      type="submit"
      :label="libelleEnvoi ?? t('commun.enregistrer')"
      :loading="envoi"
      data-test="envoyer-profil"
    />
  </component>
</template>

<style scoped>
.mnr-form-profil {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-items: flex-start;
}
.mnr-form-profil > * {
  width: 100%;
}
.mnr-form-profil > button {
  width: auto;
}
fieldset {
  min-width: 0; /* sinon un fieldset s'elargit a son contenu et deborde */
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 0;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
legend {
  font-weight: 600;
  padding: 0 6px;
}
.mnr-ligne {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr));
  gap: 14px;
}
.mnr-champ :deep(.p-select) {
  width: 100%;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
.mnr-libelle {
  font-weight: 500;
}
</style>
