<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

/** Adresse courte sans edition visible (fiche 8.3) : « prochaine edition pas encore annoncee ». */
const { t } = useI18n()
const route = useRoute()
const routeur = useRouter()
const derniere = ref<string | null>(null)
const introuvable = ref(false)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/alias/{slug}', {
    params: { path: { slug: String(route.params.slug) } },
  })
  if (!data) introuvable.value = true
  else if (data.uid) await routeur.replace(`/courses/${data.uid}`)
  else derniere.value = data.derniere
})
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <section v-else-if="derniere" data-test="edition-a-venir">
    <h1>{{ t('alias.a_venir_titre') }}</h1>
    <p>{{ t('alias.a_venir', { course: derniere }) }}</p>
    <RouterLink to="/">{{ t('alias.voir_courses') }}</RouterLink>
  </section>
</template>
