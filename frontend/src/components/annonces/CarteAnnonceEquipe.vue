<script setup lang="ts">
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import { useI18n } from 'vue-i18n'
import type { components } from '@/api/schema'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import BoutonSignaler from '@/components/moderation/BoutonSignaler.vue'
import { useReferentielsStore } from '@/stores/referentiels'
import { resume } from '@/annonces/affichage'
import DrapeauxLangues from '@/components/DrapeauxLangues.vue'

defineProps<{ annonce: components['schemas']['AnnonceEquipePublic'] }>()
const { t } = useI18n()
const referentiels = useReferentielsStore()
</script>

<template>
  <article class="mnr-carte-annonce" data-test="carte-equipe">
    <header>
      <LogoCourse :nom="annonce.profil.nom" :logo="annonce.profil.logo_url" :taille="56" />
      <div>
        <h2>
          <RouterLink :to="`/courses/${annonce.course_uid}/equipes/${annonce.id}`">
            {{ annonce.profil.nom }}
          </RouterLink>
        </h2>
        <Tag
          v-if="annonce.en_formation"
          :value="t('formation.badge')"
          severity="warn"
          data-test="badge-formation"
        />
        <p class="mnr-places" data-test="places">
          {{ t('liste.places', { n: annonce.places }, annonce.places) }}
        </p>
      </div>
    </header>
    <p class="mnr-tags">
      <Tag v-for="c in annonce.categories" :key="c.id" :value="c.nom" severity="secondary" />
      <Tag
        v-if="!annonce.categories.length"
        :value="t('liste.sans_preference')"
        severity="secondary"
      />
    </p>
    <dl>
      <dt>{{ t('liste.langues') }}</dt>
      <dd><DrapeauxLangues :codes="annonce.profil.langues_acceptees" /></dd>
      <dt>{{ t('profil.champ.niveau') }}</dt>
      <dd>{{ referentiels.libelle('niveaux', annonce.profil.niveau) }}</dd>
      <dt>{{ t('annonce.champ.objectif') }}</dt>
      <dd>{{ referentiels.libelle('objectifs', annonce.objectif) }}</dd>
    </dl>
    <p v-if="annonce.message" class="mnr-message">{{ resume(annonce.message) }}</p>
    <div class="mnr-actions">
      <Button
        as="router-link"
        :to="`/courses/${annonce.course_uid}/equipes/${annonce.id}/candidater`"
        :label="t('liste.candidater')"
        data-test="candidater"
      />
      <RouterLink :to="`/courses/${annonce.course_uid}/equipes/${annonce.id}`">
        {{ t('liste.voir_fiche') }}
      </RouterLink>
      <BoutonSignaler :id="annonce.id" type="annonce_equipe" />
    </div>
  </article>
</template>
