<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { conflit, useCoursePublication } from '@/annonces/publication'
import { annonceVide, type FormulaireAnnonce } from '@/annonces/types'
import { api, erreursDeChamps } from '@/api/client'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import FormProfilEquipe from '@/components/profils/FormProfilEquipe.vue'
import type { CoursePublic } from '@/courses/types'
import { messageModeration } from '@/moderation'
import { envoyerLogoEquipe } from '@/profils/images'
import { equipeVide, type FormulaireEquipe } from '@/profils/types'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

/**
 * Equipe en formation (fiche 6.2) : en une etape, preremplie depuis l'annonce d'equipier.
 * Categories limitees a celles ou le membre est eligible ; composition deduite du profil.
 */
const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()
const id = Number(route.params.id)
const { course, etat, chargerCourse } = useCoursePublication()

const profil = ref<FormulaireEquipe>(equipeVide())
const annonce = ref<FormulaireAnnonce>(annonceVide())
const possibles = ref<Set<number>>(new Set())
const existante = ref<number | null>(null)
const introuvable = ref(false)
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const logo = ref<File | null>(null)
/** Equipe lancee mais logo refuse : on le signale au lieu de quitter la page. */
const logoRefuse = ref<{ erreur: string; equipe: number } | null>(null)

/** La course, reduite aux categories ou le membre est eligible. */
const courseEligible = computed<CoursePublic | null>(() =>
  course.value
    ? {
        ...course.value,
        epreuves: course.value.epreuves
          .map((e) => ({ ...e, categories: e.categories.filter((c) => possibles.value.has(c.id)) }))
          .filter((e) => e.categories.length),
      }
    : null,
)

onMounted(async () => {
  const mienne = await api.GET('/api/v1/moi/annonces-equipiers/{id}', {
    params: { path: { id } },
  })
  if (!mienne.data) {
    introuvable.value = true
    return
  }
  const categorie = Number(route.query.categorie) || undefined
  const [{ data }] = await Promise.all([
    api.GET('/api/v1/annonces-equipiers/{id}/lancer-equipe', {
      params: { path: { id }, query: { categorie } },
    }),
    chargerCourse(mienne.data.course_uid),
  ])
  if (!data) return
  const v = data.valeurs
  possibles.value = new Set(data.categories_possibles.map((c) => c.id))
  existante.value = data.annonce_equipe_existante ?? null
  profil.value = {
    ...profil.value,
    nom: v.nom,
    nom_capitaine_public: v.nom_capitaine_public,
    pays: v.pays || 'FR',
    langues_acceptees: v.langues_acceptees,
    niveau: (v.niveau || '') as FormulaireEquipe['niveau'],
    pratiques: v.pratiques,
    experience_endurance: v.experience_endurance,
    courses_passees: v.courses_passees,
  }
  annonce.value = {
    ...annonce.value,
    categories: v.categories,
    places: v.places ?? null,
    objectif: v.objectif,
    participations_course: v.participations_course,
    meilleur_temps: v.meilleur_temps,
    message: v.message,
    publique: v.publique,
  }
})

async function lancer() {
  erreurs.value = {}
  envoi.value = true
  try {
    const a = annonce.value
    const { data, error, response } = await api.POST(
      '/api/v1/annonces-equipiers/{id}/lancer-equipe',
      {
        params: { path: { id } },
        body: {
          ...profil.value,
          experience_endurance: profil.value.experience_endurance ?? '',
          categories: a.categories,
          places: a.places,
          objectif: a.objectif,
          participations_course: a.participations_course ?? '',
          meilleur_temps: a.meilleur_temps,
          message: a.message,
          publique: a.publique,
        },
      },
    )
    if (data) {
      if (logo.value) {
        const resultat = await envoyerLogoEquipe(data.profil.id, logo.value)
        if (!resultat.ok) {
          logoRefuse.value = {
            erreur: resultat.erreur || t('profil.image_erreur'),
            equipe: data.profil.id,
          }
          return
        }
      }
      await routeur.push({ path: '/moi/annonces', query: { lancee: String(data.id) } })
    } else if (response.status === 409 && conflit(error).code === 'annonce_equipe_existante') {
      existante.value = conflit(error).id ?? null
    } else if (response.status === 409) {
      erreurs.value = { __all__: t('formation.non_active') }
    } else {
      erreurs.value = { __all__: messageModeration(error, t) ?? '', ...erreursDeChamps(error) }
    }
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <PageIntrouvable v-if="introuvable || etat === 'introuvable'" />
  <ProgressSpinner v-else-if="etat === 'chargement' || !courseEligible" class="mnr-chargement" />
  <section v-else class="mnr-lancer">
    <h1>{{ t('formation.titre') }}</h1>
    <Message v-if="etat === 'close'" severity="warn" data-test="inscriptions-closes">
      {{ t('annonce.inscriptions_closes') }}
    </Message>
    <Message v-else-if="logoRefuse" severity="warn" data-test="image-refusee">
      {{ t('profil.image_non_enregistree', { erreur: logoRefuse.erreur }) }}
      <RouterLink :to="`/moi/equipes/${logoRefuse.equipe}`">{{ profil.nom }}</RouterLink>
    </Message>
    <Message v-else-if="existante" severity="info" data-test="equipe-existante">
      {{ t('formation.existante') }}
      <RouterLink :to="`/moi/annonces/equipe/${existante}`">
        {{ t('formation.modifier_existante') }}
      </RouterLink>
    </Message>
    <form v-else novalidate data-test="form-lancer" @submit.prevent="lancer">
      <p>{{ t('formation.intro', { course: courseEligible.nom }) }}</p>
      <FormProfilEquipe v-model="profil" v-model:image="logo" :erreurs="erreurs" integre />
      <FormAnnonce
        v-model="annonce"
        :course="courseEligible"
        type="equipe"
        :erreurs="erreurs"
        integre
        lancement
      />
      <Button
        type="submit"
        :label="t('formation.lancer')"
        :loading="envoi"
        data-test="lancer-equipe"
      />
    </form>
  </section>
</template>

<style scoped>
.mnr-lancer form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mnr-lancer form > .p-button {
  align-self: flex-start;
}
</style>
