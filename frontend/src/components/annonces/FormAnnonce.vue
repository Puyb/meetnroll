<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  libelleRaison,
  type Eligibilite,
  type FormulaireAnnonce,
  type TypeAnnonce,
} from '@/annonces/types'
import type { CoursePublic } from '@/courses/types'
import { useReferentielsStore } from '@/stores/referentiels'

/**
 * Annonce pour une course (fiche 2.4). Equipier : categories non eligibles grisees avec leur
 * raison. ``integre`` : sans formulaire ni bouton propres (candidature en une etape, 2.9).
 */
const props = defineProps<{
  course: CoursePublic
  type: TypeAnnonce
  eligibilite?: Eligibilite[] | null
  erreurs: Record<string, string>
  integre?: boolean
  envoi?: boolean
  libelleEnvoi?: string
  /** Lancement d'une equipe en formation (fiche 6.2) : composition deduite, non affichee. */
  lancement?: boolean
}>()
const formulaire = defineModel<FormulaireAnnonce>({ required: true })
const emit = defineEmits<{ envoyer: [] }>()
const { t } = useI18n()
const referentiels = useReferentielsStore()
onMounted(() => void referentiels.charger())

const parId = computed(() => new Map((props.eligibilite ?? []).map((e) => [e.categorie_id, e])))
function etat(id: number) {
  if (props.type !== 'equipier') return { eligible: true, raisons: '' }
  const e = parId.value.get(id)
  if (!e) return { eligible: true, raisons: '' }
  return { eligible: e.eligible, raisons: e.raisons.map((r) => libelleRaison(r, t)).join(', ') }
}
const aDesCategories = computed(() => props.course.epreuves.some((e) => e.categories.length))
</script>

<template>
  <component
    :is="integre ? 'div' : 'form'"
    class="mnr-form-annonce"
    novalidate
    data-test="form-annonce"
    @submit.prevent="emit('envoyer')"
  >
    <fieldset v-if="aDesCategories" data-test="categories">
      <legend>{{ t('annonce.categories') }}</legend>
      <small class="mnr-aide">{{ t('annonce.aide_categories') }}</small>
      <div v-for="epreuve in course.epreuves" :key="epreuve.nom" class="mnr-epreuve">
        <h3 v-if="epreuve.nom">{{ epreuve.nom }}</h3>
        <label
          v-for="categorie in epreuve.categories"
          :key="categorie.id"
          class="mnr-categorie"
          :class="{ 'mnr-grisee': !etat(categorie.id).eligible }"
          data-test="categorie"
        >
          <Checkbox
            v-model="formulaire.categories"
            :value="categorie.id"
            :disabled="!etat(categorie.id).eligible"
            :input-id="`cat-${categorie.id}`"
          />
          <span>
            {{ categorie.nom }}
            <small v-if="!etat(categorie.id).eligible" class="mnr-raison" data-test="raison">
              {{ etat(categorie.id).raisons }}
            </small>
          </span>
        </label>
      </div>
      <small v-if="erreurs.categories" class="mnr-erreur">{{ erreurs.categories }}</small>
    </fieldset>

    <fieldset>
      <legend>{{ t('annonce.votre_annonce') }}</legend>
      <div v-if="type === 'equipe'" class="mnr-ligne">
        <div class="mnr-champ">
          <label for="an-places">{{ t('annonce.champ.places') }}</label>
          <InputNumber
            v-model="formulaire.places"
            input-id="an-places"
            :min="1"
            :max="99"
            :invalid="!!erreurs.places"
            data-test="places"
          />
          <small v-if="erreurs.places" class="mnr-erreur">{{ erreurs.places }}</small>
        </div>
        <div v-if="!lancement" class="mnr-champ">
          <label for="an-sexe">{{ t('annonce.champ.sexe_recherche') }}</label>
          <Select
            v-model="formulaire.sexe_recherche"
            input-id="an-sexe"
            :options="referentiels.donnees?.sexes_recherches ?? []"
            option-label="libelle"
            option-value="valeur"
          />
        </div>
      </div>
      <div v-if="type === 'equipe' && !lancement" class="mnr-ligne" data-test="composition">
        <div class="mnr-champ">
          <label for="an-composition-h">{{ t('annonce.champ.composition_h') }}</label>
          <InputNumber
            v-model="formulaire.composition_h"
            input-id="an-composition-h"
            :min="0"
            :max="99"
          />
        </div>
        <div class="mnr-champ">
          <label for="an-composition-f">{{ t('annonce.champ.composition_f') }}</label>
          <InputNumber
            v-model="formulaire.composition_f"
            input-id="an-composition-f"
            :min="0"
            :max="99"
          />
          <small v-if="erreurs.composition_h" class="mnr-erreur">{{ erreurs.composition_h }}</small>
        </div>
        <small class="mnr-aide mnr-large">{{ t('annonce.aide_composition') }}</small>
      </div>
      <div class="mnr-champ">
        <label for="an-objectif">{{ t('annonce.champ.objectif') }}</label>
        <Select
          v-model="formulaire.objectif"
          input-id="an-objectif"
          :options="referentiels.donnees?.objectifs ?? []"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.choisir')"
          :invalid="!!erreurs.objectif"
        />
        <small v-if="erreurs.objectif" class="mnr-erreur">{{ erreurs.objectif }}</small>
      </div>
      <div class="mnr-champ">
        <label for="an-participations">{{ t('annonce.champ.participations') }}</label>
        <Select
          v-model="formulaire.participations_course"
          input-id="an-participations"
          :options="referentiels.donnees?.participations ?? []"
          option-label="libelle"
          option-value="valeur"
          :placeholder="t('profil.non_renseigne')"
          show-clear
        />
      </div>
      <div class="mnr-champ">
        <label for="an-temps">{{ t('annonce.champ.meilleur_temps') }}</label>
        <InputText id="an-temps" v-model="formulaire.meilleur_temps" maxlength="200" />
        <small class="mnr-aide">{{ t('annonce.aide_meilleur_temps') }}</small>
      </div>
      <div class="mnr-champ">
        <label for="an-message">{{ t('annonce.champ.message') }}</label>
        <Textarea id="an-message" v-model="formulaire.message" rows="4" auto-resize />
      </div>
      <label v-if="type === 'equipe' && !lancement" class="mnr-publier">
        <Checkbox
          v-model="formulaire.en_formation"
          binary
          input-id="an-en-formation"
          data-test="en-formation"
        />
        <span>
          {{ t('annonce.champ.en_formation') }}
          <small class="mnr-aide">{{ t('formation.aide') }}</small>
        </span>
      </label>
      <label class="mnr-publier">
        <Checkbox
          v-model="formulaire.publique"
          binary
          input-id="an-publique"
          data-test="publique"
        />
        <span>
          {{ type === 'equipe' ? t('annonce.publier_equipe') : t('annonce.publier_equipier') }}
          <small class="mnr-aide">{{ t('annonce.aide_privee') }}</small>
        </span>
      </label>
    </fieldset>
    <p v-if="erreurs.__all__" class="mnr-erreur" data-test="erreur-generale">
      {{ erreurs.__all__ }}
    </p>
    <Button
      v-if="!integre"
      type="submit"
      :label="libelleEnvoi ?? t('commun.enregistrer')"
      :loading="envoi"
      data-test="envoyer-annonce"
    />
  </component>
</template>

<style scoped>
.mnr-form-annonce {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-items: flex-start;
}
.mnr-form-annonce > fieldset,
.mnr-form-annonce > p {
  width: 100%;
}
fieldset {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
legend {
  font-weight: 600;
  padding: 0 6px;
}
.mnr-epreuve h3 {
  margin: 4px 0 6px;
  font-size: 1rem;
}
.mnr-categorie,
.mnr-publier {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin: 6px 0;
}
.mnr-categorie span,
.mnr-publier span {
  display: flex;
  flex-direction: column;
}
.mnr-grisee {
  color: var(--mnr-texte-doux);
}
.mnr-raison {
  color: #b54708;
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
.mnr-large {
  grid-column: 1 / -1;
}
</style>
