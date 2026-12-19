<script setup lang="ts">
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { nomPays } from '@/courses/format'
import { CODES_PAYS, slugifier, type FormulaireCourse } from '@/courses/outils'

const props = defineProps<{
  erreurs: Record<string, string>
  /** « duplication » : nom, identifiant et dates seulement. */
  mode?: 'complet' | 'duplication'
  /** Propose l'identifiant a partir du nom tant qu'il n'a pas ete modifie a la main. */
  uidAutomatique?: boolean
}>()
const formulaire = defineModel<FormulaireCourse>({ required: true })
const { t, locale } = useI18n()

const complet = computed(() => props.mode !== 'duplication')
const uidTouche = ref(false)
watch(
  () => formulaire.value.nom,
  (nom) => {
    if (props.uidAutomatique && !uidTouche.value) formulaire.value.uid = slugifier(nom)
  },
)

const pays = computed(() =>
  CODES_PAYS.map((code) => ({ code, nom: nomPays(code, locale.value) })).sort((a, b) =>
    a.nom.localeCompare(b.nom, locale.value),
  ),
)
const liens = computed(() => [
  { valeur: 'officiel', libelle: t('gestion.lien.officiel') },
  { valeur: 'benevole', libelle: t('gestion.lien.benevole') },
  { valeur: 'autre', libelle: t('gestion.lien.autre') },
])
</script>

<template>
  <div class="mnr-champs-course">
    <div class="mnr-champ">
      <label for="nom">{{ t('gestion.champ.nom') }}</label>
      <InputText id="nom" v-model="formulaire.nom" data-test="nom" :invalid="!!erreurs.nom" />
      <small v-if="erreurs.nom" class="mnr-erreur">{{ erreurs.nom }}</small>
    </div>
    <div class="mnr-champ">
      <label for="uid">{{ t('gestion.champ.uid') }}</label>
      <InputText
        id="uid"
        v-model="formulaire.uid"
        data-test="uid"
        :invalid="!!erreurs.uid"
        @input="uidTouche = true"
      />
      <small class="mnr-aide">{{ t('gestion.aide.uid', { uid: formulaire.uid || '…' }) }}</small>
      <small v-if="erreurs.uid" class="mnr-erreur">{{ erreurs.uid }}</small>
    </div>
    <template v-if="complet">
      <div class="mnr-champ">
        <label for="organisateur">{{ t('gestion.champ.organisateur') }}</label>
        <InputText
          id="organisateur"
          v-model="formulaire.organisateur"
          :invalid="!!erreurs.organisateur"
        />
        <small v-if="erreurs.organisateur" class="mnr-erreur">{{ erreurs.organisateur }}</small>
      </div>
      <div class="mnr-champ">
        <label for="lien_organisation">{{ t('gestion.champ.lien_organisation') }}</label>
        <Select
          v-model="formulaire.lien_organisation"
          input-id="lien_organisation"
          :options="liens"
          option-label="libelle"
          option-value="valeur"
        />
        <small class="mnr-aide">{{ t('gestion.aide.lien_organisation') }}</small>
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="ville">{{ t('gestion.champ.ville') }}</label>
          <InputText id="ville" v-model="formulaire.ville" :invalid="!!erreurs.ville" />
          <small v-if="erreurs.ville" class="mnr-erreur">{{ erreurs.ville }}</small>
        </div>
        <div class="mnr-champ">
          <label for="pays">{{ t('gestion.champ.pays') }}</label>
          <Select
            v-model="formulaire.pays"
            input-id="pays"
            :options="pays"
            option-label="nom"
            option-value="code"
            filter
            :invalid="!!erreurs.pays"
          />
          <small v-if="erreurs.pays" class="mnr-erreur">{{ erreurs.pays }}</small>
        </div>
      </div>
      <div class="mnr-champ">
        <label for="url">{{ t('gestion.champ.url') }}</label>
        <InputText
          id="url"
          v-model="formulaire.url"
          type="url"
          placeholder="https://"
          :invalid="!!erreurs.url"
        />
        <small v-if="erreurs.url" class="mnr-erreur">{{ erreurs.url }}</small>
      </div>
      <div class="mnr-champ">
        <label for="url_inscription">{{ t('gestion.champ.url_inscription') }}</label>
        <InputText
          id="url_inscription"
          v-model="formulaire.url_inscription"
          type="url"
          placeholder="https://"
          :invalid="!!erreurs.url_inscription"
        />
        <small v-if="erreurs.url_inscription" class="mnr-erreur">
          {{ erreurs.url_inscription }}
        </small>
      </div>
      <div class="mnr-champ">
        <label for="description">{{ t('gestion.champ.description') }}</label>
        <Textarea id="description" v-model="formulaire.description" rows="5" auto-resize />
      </div>
    </template>
    <div class="mnr-ligne">
      <div class="mnr-champ">
        <label for="date_course">{{ t('gestion.champ.date_course') }}</label>
        <InputText
          id="date_course"
          v-model="formulaire.date_course"
          type="date"
          data-test="date_course"
          :invalid="!!erreurs.date_course"
        />
        <small v-if="erreurs.date_course" class="mnr-erreur">{{ erreurs.date_course }}</small>
      </div>
      <div class="mnr-champ">
        <label for="date_fermeture_inscriptions">{{ t('gestion.champ.date_fermeture') }}</label>
        <InputText
          id="date_fermeture_inscriptions"
          v-model="formulaire.date_fermeture_inscriptions"
          type="date"
          data-test="date_fermeture"
          :invalid="!!erreurs.date_fermeture_inscriptions"
        />
        <small class="mnr-aide">{{ t('gestion.aide.date_fermeture') }}</small>
        <small v-if="erreurs.date_fermeture_inscriptions" class="mnr-erreur">
          {{ erreurs.date_fermeture_inscriptions }}
        </small>
      </div>
    </div>
    <div class="mnr-champ">
      <label for="date_age">{{ t('gestion.champ.date_age') }}</label>
      <InputText id="date_age" v-model="formulaire.date_age" type="date" />
      <small class="mnr-aide">{{ t('gestion.aide.date_age') }}</small>
      <small v-if="erreurs.date_age" class="mnr-erreur">{{ erreurs.date_age }}</small>
    </div>
  </div>
</template>

<style scoped>
.mnr-champs-course {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.mnr-ligne {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr));
  gap: 14px;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
.mnr-champ :deep(.p-select) {
  width: 100%;
}
</style>
