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

defineProps<{ annonce: components['schemas']['AnnonceEquipierPublic'] }>()
const { t } = useI18n()
const referentiels = useReferentielsStore()
</script>

<template>
  <article class="mnr-carte-annonce" data-test="carte-equipier">
    <header>
      <LogoCourse :nom="annonce.profil.pseudo" :logo="annonce.profil.photo_url" :taille="56" />
      <div>
        <h2>
          <RouterLink :to="`/courses/${annonce.course_uid}/equipiers/${annonce.id}`">
            {{ annonce.profil.pseudo }}
          </RouterLink>
        </h2>
        <p class="mnr-places">
          {{ referentiels.libelle('sexes', annonce.profil.sexe) }} ·
          {{ referentiels.libelle('niveaux', annonce.profil.niveau) }} ·
          {{ referentiels.libelle('patins', annonce.profil.patins) }}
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
      <dd><DrapeauxLangues :codes="annonce.profil.langues" /></dd>
      <dt>{{ t('annonce.champ.objectif') }}</dt>
      <dd>{{ referentiels.libelle('objectifs', annonce.objectif) }}</dd>
      <template v-if="annonce.participations_course">
        <dt>{{ t('liste.participations') }}</dt>
        <dd>{{ referentiels.libelle('participations', annonce.participations_course) }}</dd>
      </template>
    </dl>
    <p v-if="annonce.message" class="mnr-message">{{ resume(annonce.message) }}</p>
    <div class="mnr-actions">
      <Button
        as="router-link"
        :to="`/courses/${annonce.course_uid}/equipiers/${annonce.id}/contacter`"
        :label="t('liste.contacter')"
        data-test="contacter"
      />
      <RouterLink :to="`/courses/${annonce.course_uid}/equipiers/${annonce.id}`">
        {{ t('liste.voir_fiche') }}
      </RouterLink>
      <BoutonSignaler :id="annonce.id" type="annonce_equipier" />
    </div>
  </article>
</template>
