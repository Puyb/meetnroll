<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import BadgeEtat from '@/components/courses/BadgeEtat.vue'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import { formaterDate } from '@/courses/format'
import type { CourseProprietaire } from '@/courses/types'

const { t, locale } = useI18n()
const courses = ref<CourseProprietaire[] | null>(null)
const erreur = ref(false)

onMounted(async () => {
  try {
    const { data } = await api.GET('/api/v1/mes-courses')
    if (data) courses.value = data
    else erreur.value = true
  } catch {
    erreur.value = true
  }
})
</script>

<template>
  <section>
    <div class="mnr-titre">
      <h1>{{ t('gestion.mes_courses') }}</h1>
      <Button
        as="router-link"
        to="/mes-courses/nouvelle"
        :label="t('gestion.creer')"
        data-test="creer-course"
      />
    </div>
    <Message v-if="erreur" severity="error">{{ t('commun.erreur_chargement') }}</Message>
    <ProgressSpinner v-else-if="courses === null" class="mnr-chargement" />
    <p v-else-if="courses.length === 0" data-test="aucune-course">{{ t('gestion.aucune') }}</p>
    <ul v-else class="mnr-liste">
      <li v-for="course in courses" :key="course.uid" data-test="ma-course">
        <LogoCourse :nom="course.nom" :logo="course.logo" :taille="56" />
        <div class="mnr-infos">
          <h2>{{ course.nom }}</h2>
          <BadgeEtat :etat="course.etat_affiche" />
          <p class="mnr-doux">
            {{ t('gestion.le', { date: formaterDate(course.date_course, locale) }) }} ·
            {{
              t('gestion.fermeture_le', {
                date: formaterDate(course.date_fermeture_inscriptions, locale),
              })
            }}
          </p>
          <p class="mnr-actions">
            <RouterLink :to="`/mes-courses/${course.uid}`">{{ t('gestion.modifier') }}</RouterLink>
            <RouterLink :to="`/mes-courses/${course.uid}/categories`">
              {{ t('gestion.categories') }}
            </RouterLink>
            <RouterLink :to="`/mes-courses/${course.uid}/statistiques`" data-test="statistiques">
              {{ t('stats.lien') }}
            </RouterLink>
            <RouterLink
              :to="{ path: '/mes-courses/nouvelle', query: { source: course.uid } }"
              data-test="dupliquer"
            >
              {{ t('gestion.dupliquer') }}
            </RouterLink>
            <RouterLink :to="`/mes-courses/${course.uid}/moderation`" data-test="moderation">
              {{ t('moderation_course.lien') }}
              <span v-if="course.moderation_a_traiter" class="mnr-a-traiter">{{
                course.moderation_a_traiter
              }}</span>
            </RouterLink>
            <RouterLink v-if="course.visible" :to="`/courses/${course.uid}`">
              {{ t('gestion.voir') }}
            </RouterLink>
          </p>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.mnr-titre {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.mnr-titre :deep(a) {
  text-decoration: none;
}
.mnr-liste {
  list-style: none;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.mnr-liste li {
  display: flex;
  gap: 14px;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-infos h2 {
  margin: 0 0 6px;
  font-size: 1.1rem;
}
.mnr-infos p {
  margin: 6px 0 0;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
}
.mnr-a-traiter {
  display: inline-block;
  min-width: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: #d92d20;
  color: #fff;
  font-size: 0.75rem;
  text-align: center;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
