<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import CarteCourse from '@/components/courses/CarteCourse.vue'
import type { CourseCarte } from '@/courses/types'

const { t } = useI18n()
const courses = ref<CourseCarte[] | null>(null)
const erreur = ref(false)

onMounted(async () => {
  try {
    const { data, error } = await api.GET('/api/v1/courses')
    if (error || !data) erreur.value = true
    else courses.value = data
  } catch {
    erreur.value = true
  }
})
</script>

<template>
  <section>
    <header class="mnr-bandeau">
      <h1>Meet and Roll</h1>
      <p class="mnr-accroche">{{ t('accueil.titre') }}</p>
      <p>{{ t('site.slogan') }}</p>
    </header>

    <Message v-if="erreur" severity="error" data-test="erreur">{{
      t('commun.erreur_chargement')
    }}</Message>
    <ProgressSpinner v-else-if="courses === null" class="mnr-chargement" />
    <div v-else-if="courses.length === 0" class="mnr-vide" data-test="aucune-course">
      <p>{{ t('accueil.aucune_course') }}</p>
      <RouterLink to="/mes-courses/nouvelle">{{ t('accueil.creer_course') }}</RouterLink>
    </div>
    <div v-else class="mnr-grille">
      <CarteCourse v-for="course in courses" :key="course.uid" :course="course" />
    </div>
  </section>
</template>

<style scoped>
.mnr-bandeau h1 {
  margin-bottom: 4px;
}
.mnr-accroche {
  margin: 0 0 4px;
  font-size: 1.3rem;
  font-weight: 600;
}
.mnr-grille {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr));
  gap: 16px;
  margin-top: 24px;
}
.mnr-vide {
  margin-top: 24px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
