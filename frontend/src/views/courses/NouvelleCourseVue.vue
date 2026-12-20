<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import Select from 'primevue/select'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import ChampsCourse from '@/components/courses/ChampsCourse.vue'
import ChampImage from '@/components/profils/ChampImage.vue'
import {
  anneeSuivante,
  formulaireVide,
  transmettreErreurLogo,
  versApi,
} from '@/courses/outils'
import type { components } from '@/api/schema'
import type { CourseProprietaire } from '@/courses/types'
import { envoyerLogoCourse } from '@/profils/images'

type Modele = components['schemas']['ModeleOut']

const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()

const mesCourses = ref<CourseProprietaire[]>([])
const modeles = ref<Modele[]>([])
const modeleUid = ref<string | null>(null)
const depart = ref<'zero' | 'copie' | 'modele'>(route.query.source ? 'copie' : 'zero')
const sourceUid = ref<string | null>((route.query.source as string | undefined) ?? null)
const formulaire = ref(formulaireVide())
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
/** Logo choisi avant la creation : envoye juste apres (l'API demande une course existante). */
const logo = ref<File | null>(null)
/** Duplication : le logo de la source est copie, sauf s'il est retire ici. */
const garderLogoSource = ref(true)

const source = computed(() => mesCourses.value.find((c) => c.uid === sourceUid.value) ?? null)
const modele = computed(() => modeles.value.find((m) => m.uid === modeleUid.value) ?? null)

onMounted(async () => {
  const [{ data }, reponseModeles] = await Promise.all([
    api.GET('/api/v1/mes-courses'),
    api.GET('/api/v1/courses/modeles'),
  ])
  mesCourses.value = data ?? []
  modeles.value = reponseModeles.data ?? []
  if (sourceUid.value && !source.value) sourceUid.value = null
  preremplir()
})

/** Duplication : nom et identifiant de la source, annee suivante ; dates a saisir. */
function preremplir() {
  if (depart.value === 'modele' && modele.value) {
    // Modele (fiche 8.3) : ni organisateur, ni site, ni logo de l'organisation source
    formulaire.value = {
      ...formulaireVide(),
      description: modele.value.description,
      pays: modele.value.pays || 'FR',
    }
    return
  }
  if (depart.value !== 'copie' || !source.value) return
  formulaire.value = {
    ...formulaireVide(),
    nom: anneeSuivante(source.value.nom),
    uid: anneeSuivante(source.value.uid),
  }
}
watch([depart, sourceUid, modeleUid], preremplir)
watch(sourceUid, () => (garderLogoSource.value = true))

const apercuLogo = computed(() =>
  depart.value === 'copie' && garderLogoSource.value ? (source.value?.logo ?? null) : null,
)

function retirerLogo() {
  logo.value = null
  garderLogoSource.value = false
}

/** Apres la creation : logo choisi, ou logo copie retire. Une erreur est montree sur la page de
 * gestion, ou la course existe deja. */
async function appliquerLogo(uid: string): Promise<string> {
  if (logo.value) {
    const resultat = await envoyerLogoCourse(uid, logo.value)
    return resultat.ok ? '' : resultat.erreur || t('gestion.logo_erreur')
  }
  if (depart.value === 'copie' && !garderLogoSource.value && source.value?.logo) {
    await api.DELETE('/api/v1/courses/{uid}/logo', { params: { path: { uid } } })
  }
  return ''
}

async function enregistrer() {
  erreurs.value = {}
  envoi.value = true
  try {
    const corps = versApi(formulaire.value)
    const { data, error } =
      depart.value === 'copie' && source.value
        ? await api.POST('/api/v1/courses/{uid}/dupliquer', {
            params: { path: { uid: source.value.uid } },
            body: {
              nom: corps.nom,
              uid: corps.uid,
              date_course: corps.date_course,
              date_fermeture_inscriptions: corps.date_fermeture_inscriptions,
              date_age: corps.date_age,
            },
          })
        : await api.POST('/api/v1/courses', {
            body: {
              ...corps,
              depuis_modele: depart.value === 'modele' && modele.value ? modele.value.uid : '',
            },
          })
    if (data) {
      transmettreErreurLogo(await appliquerLogo(data.uid))
      await routeur.push(`/mes-courses/${data.uid}`)
    } else erreurs.value = erreursDeChamps(error)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="mnr-formulaire-course">
    <h1>{{ t('gestion.creer') }}</h1>
    <fieldset v-if="mesCourses.length || modeles.length" class="mnr-depart">
      <legend>{{ t('gestion.depart') }}</legend>
      <label class="mnr-choix">
        <RadioButton v-model="depart" value="zero" data-test="depart-zero" />
        {{ t('gestion.depart_zero') }}
      </label>
      <label v-if="mesCourses.length" class="mnr-choix">
        <RadioButton v-model="depart" value="copie" data-test="depart-copie" />
        {{ t('gestion.depart_copie') }}
      </label>
      <label v-if="modeles.length" class="mnr-choix">
        <RadioButton v-model="depart" value="modele" data-test="depart-modele" />
        {{ t('modeles.depart') }}
      </label>
      <Select
        v-if="depart === 'copie'"
        v-model="sourceUid"
        :options="mesCourses"
        option-label="nom"
        option-value="uid"
        :placeholder="t('gestion.choisir_source')"
        data-test="source"
      />
      <small v-if="depart === 'copie'" class="mnr-aide">{{ t('gestion.aide.duplication') }}</small>
      <template v-if="depart === 'modele'">
        <label
          v-for="m in modeles"
          :key="m.uid"
          class="mnr-choix mnr-modele"
          :data-test="`modele-${m.uid}`"
        >
          <RadioButton v-model="modeleUid" :value="m.uid" />
          <span>
            <strong>{{ m.nom }}</strong>
            <small class="mnr-aide">
              {{
                [
                  m.epreuves.join(', '),
                  t('modeles.categories', { n: m.nb_categories }, m.nb_categories),
                ]
                  .filter(Boolean)
                  .join(' · ')
              }}
            </small>
            <small v-if="m.description" class="mnr-aide">{{ m.description }}</small>
          </span>
        </label>
        <small class="mnr-aide">{{ t('modeles.aide') }}</small>
      </template>
    </fieldset>

    <form
      v-if="depart === 'zero' || (depart === 'copie' && source) || (depart === 'modele' && modele)"
      novalidate
      @submit.prevent="enregistrer"
    >
      <ChampsCourse
        v-model="formulaire"
        :erreurs="erreurs"
        :mode="depart === 'copie' ? 'duplication' : 'complet'"
        :uid-automatique="depart === 'zero'"
      />
      <div class="mnr-champ" data-test="champ-logo">
        <span class="mnr-libelle">{{ t('gestion.logo') }}</span>
        <ChampImage :url="apercuLogo" @choisi="logo = $event" @supprime="retirerLogo" />
      </div>
      <Message v-if="erreurs.__all__" severity="error">{{ erreurs.__all__ }}</Message>
      <p class="mnr-aide">{{ t('gestion.aide.activation') }}</p>
      <Button type="submit" :label="t('gestion.creer')" :loading="envoi" data-test="enregistrer" />
    </form>
  </section>
</template>

<style scoped>
.mnr-formulaire-course {
  max-width: 640px;
}
.mnr-formulaire-course form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-items: flex-start;
}
.mnr-formulaire-course form > :first-child {
  width: 100%;
}
.mnr-depart {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0 0 20px;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-choix {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
.mnr-libelle {
  font-weight: 500;
}
.mnr-modele {
  align-items: flex-start;
}
.mnr-modele span {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
</style>
