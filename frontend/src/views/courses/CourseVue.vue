<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import BlocGroupes from '@/components/courses/BlocGroupes.vue'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import PageIntrouvable from '@/views/PageIntrouvable.vue'
import { conditionsCategorie, formaterDate, lieu } from '@/courses/format'
import type { CoursePublic, CourseTerminee } from '@/courses/types'
import { useAuthStore } from '@/stores/auth'

const { t, locale } = useI18n()
const route = useRoute()
const auth = useAuthStore()
/** Annonce d'equipier active du visiteur sur cette course (lien de la fiche 6.2). */
const monAnnonceEquipier = ref<number | null>(null)

async function chargerMonAnnonce(uid: string) {
  monAnnonceEquipier.value = null
  if (!auth.connecte) return
  const { data } = await api.GET('/api/v1/moi/annonces')
  const groupe = (data ?? []).find((g) => g.course.uid === uid)
  monAnnonceEquipier.value = groupe?.equipiers.find((a) => a.statut === 'active')?.id ?? null
}
const lienLancer = computed(() =>
  monAnnonceEquipier.value
    ? `/moi/annonces/equipier/${monAnnonceEquipier.value}/lancer-equipe`
    : '',
)

type Etat =
  | { type: 'chargement' }
  | { type: 'course'; course: CoursePublic }
  | { type: 'terminee'; course: CourseTerminee }
  | { type: 'introuvable' }
  | { type: 'erreur' }
const etat = ref<Etat>({ type: 'chargement' })

async function charger(uid: string) {
  etat.value = { type: 'chargement' }
  try {
    const { data, error, response } = await api.GET('/api/v1/courses/{uid}', {
      params: { path: { uid } },
    })
    if (data) {
      etat.value = { type: 'course', course: data }
      document.title = `${data.nom} · Meet and Roll`
    } else if (response.status === 410) {
      etat.value = { type: 'terminee', course: error as CourseTerminee }
    } else if (response.status === 404) {
      etat.value = { type: 'introuvable' }
    } else {
      etat.value = { type: 'erreur' }
    }
  } catch {
    etat.value = { type: 'erreur' }
  }
}

watch(
  () => route.params.uid as string,
  (uid) => {
    if (!uid) return
    void charger(uid)
    void chargerMonAnnonce(uid)
  },
  { immediate: true },
)
</script>

<template>
  <ProgressSpinner v-if="etat.type === 'chargement'" class="mnr-chargement" />
  <PageIntrouvable v-else-if="etat.type === 'introuvable'" />
  <Message v-else-if="etat.type === 'erreur'" severity="error">
    {{ t('commun.erreur_chargement') }}
  </Message>

  <section v-else-if="etat.type === 'terminee'" data-test="course-terminee">
    <h1>{{ etat.course.nom }}</h1>
    <p>{{ t('course.terminee', { date: formaterDate(etat.course.date_course, locale) }) }}</p>
    <RouterLink to="/">{{ t('introuvable.retour') }}</RouterLink>
  </section>

  <article v-else class="mnr-course" data-test="page-course">
    <header class="mnr-course-entete">
      <LogoCourse :nom="etat.course.nom" :logo="etat.course.logo" :taille="96" />
      <div>
        <h1>{{ etat.course.nom }}</h1>
        <p class="mnr-doux">
          {{ formaterDate(etat.course.date_course, locale) }} ·
          {{ lieu(etat.course.ville, etat.course.pays, locale) }}
        </p>
        <p class="mnr-doux">{{ t('course.organise_par', { nom: etat.course.organisateur }) }}</p>
        <p class="mnr-liens">
          <a :href="etat.course.url" target="_blank" rel="noopener">{{ t('course.site') }}</a>
          <a
            v-if="etat.course.url_inscription"
            :href="etat.course.url_inscription"
            target="_blank"
            rel="noopener"
            data-test="lien-inscription"
            >{{ t('course.inscriptions_officielles') }}</a
          >
        </p>
      </div>
    </header>

    <p v-if="etat.course.description" class="mnr-description">{{ etat.course.description }}</p>

    <section class="mnr-actions" data-test="actions">
      <Message
        v-if="etat.course.periode === 'close'"
        severity="warn"
        data-test="inscriptions-closes"
      >
        {{
          t('course.closes_depuis', {
            date: formaterDate(etat.course.date_fermeture_inscriptions, locale),
          })
        }}
      </Message>
      <p class="mnr-doux">
        {{ t('course.nb_equipiers', { n: etat.course.nb_equipiers }, etat.course.nb_equipiers) }}
        ·
        {{ t('course.nb_equipes', { n: etat.course.nb_equipes }, etat.course.nb_equipes) }}
      </p>
      <div class="mnr-boutons">
        <Button
          as="router-link"
          :to="`/courses/${etat.course.uid}/equipes`"
          :label="t('course.sans_equipe')"
        />
        <Button
          as="router-link"
          :to="`/courses/${etat.course.uid}/equipiers`"
          :label="t('course.avec_equipe')"
          severity="secondary"
        />
      </div>
      <p v-if="etat.course.periode === 'ouverte'" class="mnr-liens" data-test="liens-publier">
        <RouterLink :to="`/courses/${etat.course.uid}/publier/equipier`">
          {{ t('course.publier_equipier') }}
        </RouterLink>
        <RouterLink :to="`/courses/${etat.course.uid}/publier/equipe`">
          {{ t('course.publier_equipe') }}
        </RouterLink>
      </p>
    </section>

    <BlocGroupes v-if="etat.course.periode === 'ouverte'" :uid="etat.course.uid">
      <RouterLink v-if="lienLancer" :to="lienLancer" data-test="lancer-equipe">
        {{ t('formation.lien') }}
      </RouterLink>
    </BlocGroupes>

    <section v-if="etat.course.epreuves.length" data-test="categories">
      <h2>{{ t('course.categories') }}</h2>
      <div v-for="epreuve in etat.course.epreuves" :key="epreuve.nom" class="mnr-epreuve">
        <h3 v-if="epreuve.nom" data-test="epreuve">{{ epreuve.nom }}</h3>
        <ul class="mnr-categories">
          <li v-for="categorie in epreuve.categories" :key="categorie.code">
            <strong>{{ categorie.nom }}</strong>
            <span class="mnr-doux"> — {{ conditionsCategorie(categorie, t).join(' · ') }}</span>
            <p v-if="categorie.description" class="mnr-doux">{{ categorie.description }}</p>
          </li>
        </ul>
      </div>
    </section>
  </article>
</template>

<style scoped>
.mnr-course-entete {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  flex-wrap: wrap;
}
.mnr-course-entete h1 {
  margin: 0 0 4px;
}
.mnr-course-entete p {
  margin: 2px 0;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-liens {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
.mnr-description {
  white-space: pre-line;
}
.mnr-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 20px 0;
  padding: 16px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mnr-boutons :deep(a) {
  text-decoration: none;
}
.mnr-categories {
  padding-left: 18px;
}
.mnr-categories li {
  margin-bottom: 8px;
}
.mnr-categories p {
  margin: 2px 0 0;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
