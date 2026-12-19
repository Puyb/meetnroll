<script setup lang="ts">
import Button from 'primevue/button'
import { useI18n } from 'vue-i18n'
import { formaterDate, lieu } from '@/courses/format'
import type { CourseCarte } from '@/courses/types'
import LogoCourse from './LogoCourse.vue'

defineProps<{ course: CourseCarte }>()
const { t, locale } = useI18n()
</script>

<template>
  <article class="mnr-carte" data-test="carte-course">
    <RouterLink :to="`/courses/${course.uid}`" class="mnr-carte-entete">
      <LogoCourse :nom="course.nom" :logo="course.logo" />
      <div>
        <h2 class="mnr-carte-nom">{{ course.nom }}</h2>
        <p class="mnr-carte-infos">
          {{ formaterDate(course.date_course, locale) }} ·
          {{ lieu(course.ville, course.pays, locale) }}
        </p>
      </div>
    </RouterLink>
    <p class="mnr-carte-compteurs" data-test="compteurs">
      {{ t('course.nb_equipiers', { n: course.nb_equipiers }, course.nb_equipiers) }} ·
      {{ t('course.nb_equipes', { n: course.nb_equipes }, course.nb_equipes) }}
    </p>
    <p v-if="course.periode === 'close'" class="mnr-carte-close" data-test="inscriptions-closes">
      {{ t('course.inscriptions_closes') }}
    </p>
    <div class="mnr-carte-actions">
      <Button
        as="router-link"
        :to="`/courses/${course.uid}/equipes`"
        :label="t('course.sans_equipe')"
        data-test="bouton-equipes"
      />
      <Button
        as="router-link"
        :to="`/courses/${course.uid}/equipiers`"
        :label="t('course.avec_equipe')"
        severity="secondary"
        data-test="bouton-equipiers"
      />
    </div>
  </article>
</template>

<style scoped>
.mnr-carte {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
  background: #fff;
}
.mnr-carte-entete {
  display: flex;
  gap: 14px;
  align-items: center;
  color: inherit;
  text-decoration: none;
}
.mnr-carte-nom {
  margin: 0 0 4px;
  font-size: 1.15rem;
}
.mnr-carte-infos,
.mnr-carte-compteurs {
  margin: 0;
  color: var(--mnr-texte-doux);
}
.mnr-carte-close {
  margin: 0;
  font-weight: 600;
  color: #b54708;
}
.mnr-carte-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: auto;
}
.mnr-carte-actions :deep(a) {
  text-align: center;
  text-decoration: none;
}
</style>
