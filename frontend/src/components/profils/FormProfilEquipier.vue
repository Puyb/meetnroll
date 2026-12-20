<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import type { FormulaireEquipier } from '@/profils/types'
import { useReferentielsStore } from '@/stores/referentiels'
import ChampImage from './ChampImage.vue'
import ChampLangues from './ChampLangues.vue'
import ChampPratiques from './ChampPratiques.vue'

/**
 * Profil d'equipier (fiche 2.3). Ni pays, ni ville, ni code postal (Q17).
 * ``integre`` : sans bouton d'envoi, pour la candidature en une etape (fiche 2.9).
 */
defineProps<{
  erreurs: Record<string, string>
  integre?: boolean
  envoi?: boolean
  libelleEnvoi?: string
  erreurImage?: string
}>()
const formulaire = defineModel<FormulaireEquipier>({ required: true })
/** Image choisie avant la creation du profil (envoyee par le parent ensuite). */
const image = defineModel<File | null>('image', { default: null })
const emit = defineEmits<{ envoyer: [] }>()
const { t } = useI18n()
const referentiels = useReferentielsStore()
onMounted(() => void referentiels.charger())
</script>

<template>
  <component
    :is="integre ? 'div' : 'form'"
    class="mnr-form-profil"
    novalidate
    data-test="form-equipier"
    @submit.prevent="emit('envoyer')"
  >
    <Message severity="info" :closable="false">{{ t('profil.equipier_public') }}</Message>
    <fieldset>
      <legend>{{ t('profil.obligatoire') }}</legend>
      <div class="mnr-champ">
        <label for="eq-pseudo">{{ t('profil.champ.pseudo') }}</label>
        <InputText
          id="eq-pseudo"
          v-model="formulaire.pseudo"
          maxlength="30"
          data-test="pseudo"
          :invalid="!!erreurs.pseudo"
        />
        <small v-if="erreurs.pseudo" class="mnr-erreur">{{ erreurs.pseudo }}</small>
      </div>
      <div class="mnr-champ">
        <label for="eq-naissance">{{ t('profil.champ.date_naissance') }}</label>
        <InputText
          id="eq-naissance"
          v-model="formulaire.date_naissance"
          type="date"
          data-test="date_naissance"
          :invalid="!!erreurs.date_naissance"
        />
        <small class="mnr-aide">{{ t('profil.aide.date_naissance') }}</small>
        <small v-if="erreurs.date_naissance" class="mnr-erreur" data-test="erreur-date_naissance">
          {{ erreurs.date_naissance }}
        </small>
      </div>
      <div class="mnr-champ">
        <label for="eq-sexe">{{ t('profil.champ.sexe') }}</label>
        <Select
          v-model="formulaire.sexe"
          input-id="eq-sexe"
          :options="referentiels.donnees?.sexes ?? []"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.choisir')"
          :invalid="!!erreurs.sexe"
        />
        <small v-if="erreurs.sexe" class="mnr-erreur">{{ erreurs.sexe }}</small>
      </div>
      <div class="mnr-champ">
        <label for="eq-langues">{{ t('profil.champ.langues') }}</label>
        <ChampLangues
          v-model="formulaire.langues"
          input-id="eq-langues"
          :invalide="!!erreurs.langues"
        />
        <small v-if="erreurs.langues" class="mnr-erreur">{{ erreurs.langues }}</small>
      </div>
      <div class="mnr-champ">
        <span class="mnr-libelle">{{ t('profil.champ.pratiques') }}</span>
        <ChampPratiques v-model="formulaire.pratiques" prefixe="eq-pratique" />
        <small v-if="erreurs.pratiques" class="mnr-erreur">{{ erreurs.pratiques }}</small>
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="eq-niveau">{{ t('profil.champ.niveau') }}</label>
          <Select
            v-model="formulaire.niveau"
            input-id="eq-niveau"
            :options="referentiels.donnees?.niveaux ?? []"
            option-label="libelle"
            option-value="valeur"
            :placeholder="t('profil.choisir')"
            :invalid="!!erreurs.niveau"
          />
          <small v-if="erreurs.niveau" class="mnr-erreur">{{ erreurs.niveau }}</small>
        </div>
        <div class="mnr-champ">
          <label for="eq-patins">{{ t('profil.champ.patins') }}</label>
          <Select
            v-model="formulaire.patins"
            input-id="eq-patins"
            :options="referentiels.donnees?.patins ?? []"
            option-label="libelle"
            option-value="valeur"
            :placeholder="t('profil.choisir')"
            :invalid="!!erreurs.patins"
          />
          <small v-if="erreurs.patins" class="mnr-erreur">{{ erreurs.patins }}</small>
        </div>
      </div>
    </fieldset>
    <fieldset>
      <legend>{{ t('profil.facultatif') }}</legend>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="eq-club">{{ t('profil.champ.club') }}</label>
          <InputText id="eq-club" v-model="formulaire.club" />
        </div>
        <div class="mnr-champ">
          <label for="eq-experience">{{ t('profil.champ.experience') }}</label>
          <Select
            v-model="formulaire.experience_endurance"
            input-id="eq-experience"
            :options="referentiels.donnees?.experiences ?? []"
            option-label="libelle"
            option-value="valeur"
            :placeholder="t('profil.non_renseigne')"
            show-clear
          />
        </div>
      </div>
      <div class="mnr-champ">
        <label for="eq-courses">{{ t('profil.champ.courses_passees') }}</label>
        <Textarea id="eq-courses" v-model="formulaire.courses_passees" rows="2" auto-resize />
      </div>
      <div class="mnr-champ">
        <label for="eq-presentation">{{ t('profil.champ.presentation') }}</label>
        <Textarea id="eq-presentation" v-model="formulaire.presentation" rows="4" auto-resize />
      </div>
      <slot name="image">
        <div class="mnr-champ" data-test="champ-image">
          <span class="mnr-libelle">{{ t('profil.champ.photo') }}</span>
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
