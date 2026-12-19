<script setup lang="ts">
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { libelleSexe } from '@/courses/format'
import { proposerCode } from '@/courses/outils'
import type { Categorie, CategorieIn } from '@/courses/types'

const props = defineProps<{
  /** Categorie modifiee, ou null pour une nouvelle categorie. */
  categorie: Categorie | null
  epreuves: string[]
  codesExistants: string[]
  erreurs: Record<string, string>
  envoi: boolean
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistrer: [valeurs: CategorieIn] }>()
const { t } = useI18n()

function vide(): CategorieIn {
  return {
    nom: '',
    code: '',
    epreuve: '',
    min_equipiers: 2,
    max_equipiers: 10,
    min_age: null,
    max_age: null,
    sexe: '',
    patins: 'indifferent',
    description: '',
  }
}

const valeurs = ref<CategorieIn>(vide())
const codeTouche = ref(false)
watch(visible, (ouvert) => {
  if (!ouvert) return
  const c = props.categorie
  valeurs.value = c
    ? {
        nom: c.nom,
        code: c.code,
        epreuve: c.epreuve,
        min_equipiers: c.min_equipiers,
        max_equipiers: c.max_equipiers,
        min_age: c.min_age,
        max_age: c.max_age,
        sexe: c.sexe,
        patins: c.patins,
        description: c.description,
      }
    : vide()
  codeTouche.value = !!c
})
watch(
  () => valeurs.value.nom,
  (nom) => {
    if (!codeTouche.value) valeurs.value.code = proposerCode(nom, props.codesExistants)
  },
)

const aucunMembreEligible = computed(
  () =>
    valeurs.value.max_age !== null &&
    valeurs.value.max_age !== undefined &&
    valeurs.value.max_age < 18,
)
// PrimeVue Select considere '' comme « aucune selection » : valeur 'aucun' a l'affichage.
const sexes = computed(() =>
  (['aucun', 'H', 'F', 'HX', 'FX', 'X'] as const).map((valeur) => ({
    valeur,
    libelle: libelleSexe(valeur === 'aucun' ? '' : valeur, t),
  })),
)
const sexe = computed({
  get: () => valeurs.value.sexe || 'aucun',
  set: (valeur: string) => {
    valeurs.value.sexe = (valeur === 'aucun' ? '' : valeur) as CategorieIn['sexe']
  },
})
const patins = computed(() => [
  { valeur: 'indifferent', libelle: t('categorie.patins_indifferent') },
  { valeur: 'en_ligne', libelle: t('categorie.patins_en_ligne') },
  { valeur: 'quad', libelle: t('categorie.patins_quad') },
])
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="categorie ? t('categories.modifier') : t('categories.ajouter')"
    class="mnr-dialogue-categorie"
    :style="{ width: '560px', maxWidth: 'calc(100vw - 16px)' }"
  >
    <form
      id="form-categorie"
      novalidate
      class="mnr-form"
      @submit.prevent="emit('enregistrer', valeurs)"
    >
      <div class="mnr-champ">
        <label for="cat-nom">{{ t('categories.champ.nom') }}</label>
        <InputText
          id="cat-nom"
          v-model="valeurs.nom"
          data-test="cat-nom"
          :invalid="!!erreurs.nom"
        />
        <small v-if="erreurs.nom" class="mnr-erreur">{{ erreurs.nom }}</small>
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="cat-code">{{ t('categories.champ.code') }}</label>
          <InputText
            id="cat-code"
            v-model="valeurs.code"
            data-test="cat-code"
            :invalid="!!erreurs.code"
            @input="codeTouche = true"
          />
          <small v-if="erreurs.code" class="mnr-erreur">{{ erreurs.code }}</small>
        </div>
        <div class="mnr-champ">
          <label for="cat-epreuve">{{ t('categories.champ.epreuve') }}</label>
          <InputText id="cat-epreuve" v-model="valeurs.epreuve" list="cat-epreuves" />
          <datalist id="cat-epreuves">
            <option v-for="epreuve in epreuves" :key="epreuve" :value="epreuve" />
          </datalist>
          <small class="mnr-aide">{{ t('categories.aide.epreuve') }}</small>
        </div>
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="cat-min-equipiers">{{ t('categories.champ.min_equipiers') }}</label>
          <InputNumber
            v-model="valeurs.min_equipiers"
            input-id="cat-min-equipiers"
            :min="1"
            :max="99"
            :invalid="!!erreurs.min_equipiers"
          />
          <small v-if="erreurs.min_equipiers" class="mnr-erreur">{{ erreurs.min_equipiers }}</small>
        </div>
        <div class="mnr-champ">
          <label for="cat-max-equipiers">{{ t('categories.champ.max_equipiers') }}</label>
          <InputNumber
            v-model="valeurs.max_equipiers"
            input-id="cat-max-equipiers"
            :min="1"
            :max="99"
            :invalid="!!erreurs.max_equipiers"
          />
          <small v-if="erreurs.max_equipiers" class="mnr-erreur">{{ erreurs.max_equipiers }}</small>
        </div>
      </div>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="cat-min-age">{{ t('categories.champ.min_age') }}</label>
          <InputNumber v-model="valeurs.min_age" input-id="cat-min-age" :min="0" :max="120" />
          <small v-if="erreurs.min_age" class="mnr-erreur">{{ erreurs.min_age }}</small>
        </div>
        <div class="mnr-champ">
          <label for="cat-max-age">{{ t('categories.champ.max_age') }}</label>
          <InputNumber
            v-model="valeurs.max_age"
            input-id="cat-max-age"
            :min="0"
            :max="120"
            :invalid="!!erreurs.max_age"
          />
          <small v-if="erreurs.max_age" class="mnr-erreur">{{ erreurs.max_age }}</small>
        </div>
      </div>
      <Message v-if="aucunMembreEligible" severity="warn" data-test="avertissement-dialogue">
        {{ t('categories.aucun_membre_eligible') }}
      </Message>
      <div class="mnr-ligne">
        <div class="mnr-champ">
          <label for="cat-sexe">{{ t('categories.champ.sexe') }}</label>
          <Select
            v-model="sexe"
            input-id="cat-sexe"
            :options="sexes"
            option-label="libelle"
            option-value="valeur"
          />
        </div>
        <div class="mnr-champ">
          <label for="cat-patins">{{ t('categories.champ.patins') }}</label>
          <Select
            v-model="valeurs.patins"
            input-id="cat-patins"
            :options="patins"
            option-label="libelle"
            option-value="valeur"
          />
        </div>
      </div>
      <div class="mnr-champ">
        <label for="cat-description">{{ t('categories.champ.description') }}</label>
        <Textarea id="cat-description" v-model="valeurs.description" rows="3" auto-resize />
        <small class="mnr-aide">{{ t('categories.aide.description') }}</small>
      </div>
      <Message v-if="erreurs.__all__" severity="error">{{ erreurs.__all__ }}</Message>
    </form>
    <template #footer>
      <Button :label="t('commun.annuler')" severity="secondary" text @click="visible = false" />
      <Button
        type="submit"
        form="form-categorie"
        :label="t('commun.enregistrer')"
        :loading="envoi"
        data-test="cat-enregistrer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.mnr-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.mnr-ligne {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr));
  gap: 14px;
}
.mnr-champ :deep(.p-select),
.mnr-champ :deep(.p-inputnumber),
.mnr-champ :deep(.p-inputnumber input) {
  width: 100%;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
</style>
