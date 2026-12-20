<script setup lang="ts">
import Button from 'primevue/button'
import ProgressSpinner from 'primevue/progressspinner'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import type { EquipeProprietaire } from '@/profils/types'

const { t } = useI18n()
const equipes = ref<EquipeProprietaire[] | null>(null)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/moi/equipes')
  equipes.value = data ?? []
})
</script>

<template>
  <section>
    <div class="mnr-titre">
      <h1>{{ t('profil.mes_equipes') }}</h1>
      <Button
        as="router-link"
        to="/moi/equipes/nouvelle"
        :label="t('profil.nouvelle_equipe')"
        data-test="nouvelle-equipe"
      />
    </div>
    <ProgressSpinner v-if="equipes === null" class="mnr-chargement" />
    <p v-else-if="equipes.length === 0" data-test="aucune-equipe">
      {{ t('profil.aucune_equipe') }}
    </p>
    <ul v-else class="mnr-liste">
      <li v-for="equipe in equipes" :key="equipe.id" data-test="equipe">
        <LogoCourse :nom="equipe.nom" :logo="equipe.logo_url" :taille="48" />
        <RouterLink :to="`/moi/equipes/${equipe.id}`">{{ equipe.nom }}</RouterLink>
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
  gap: 10px;
}
.mnr-liste li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
