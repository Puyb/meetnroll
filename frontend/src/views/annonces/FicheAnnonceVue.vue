<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import Tag from 'primevue/tag'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { nomLangue } from '@/annonces/affichage'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import BoutonSignaler from '@/components/moderation/BoutonSignaler.vue'
import DialogueSuspendre from '@/components/moderation/DialogueSuspendre.vue'
import { nomPays } from '@/courses/format'
import type { CoursePublic } from '@/courses/types'
import { useReferentielsStore } from '@/stores/referentiels'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

type FicheEquipier = components['schemas']['AnnonceEquipierFiche']
type FicheEquipe = components['schemas']['AnnonceEquipeFiche']

const { t, locale } = useI18n()
const route = useRoute()
const referentiels = useReferentielsStore()
onMounted(() => void referentiels.charger())

const type = computed(() => (route.meta.typeFiche as 'equipier' | 'equipe') ?? 'equipier')
const etat = ref<'chargement' | 'ok' | 'introuvable'>('chargement')
const equipier = ref<FicheEquipier | null>(null)
const equipe = ref<FicheEquipe | null>(null)
const course = ref<CoursePublic | null>(null)

async function charger() {
  etat.value = 'chargement'
  equipier.value = equipe.value = null
  const id = Number(route.params.id)
  const uid = route.params.uid as string
  const [fiche, reponseCourse] = await Promise.all([
    type.value === 'equipier'
      ? api.GET('/api/v1/annonces-equipiers/{id}', { params: { path: { id } } })
      : api.GET('/api/v1/annonces-equipes/{id}', { params: { path: { id } } }),
    api.GET('/api/v1/courses/{uid}', { params: { path: { uid } } }),
  ])
  if (!fiche.data || fiche.data.course_uid !== uid) {
    etat.value = 'introuvable'
    return
  }
  if (type.value === 'equipier') equipier.value = fiche.data as FicheEquipier
  else equipe.value = fiche.data as FicheEquipe
  course.value = reponseCourse.data ?? null
  etat.value = 'ok'
  const nom = equipe.value?.profil.nom ?? equipier.value?.profil.pseudo
  if (nom && course.value) document.title = `${nom} · ${course.value.nom} · Meet and Roll`
}
watch(() => [route.params.uid, route.params.id, type.value], charger, { immediate: true })

const annonce = computed(() => equipier.value ?? equipe.value)
const close = computed(() => course.value?.periode !== 'ouverte')
const lienContact = computed(() =>
  annonce.value
    ? type.value === 'equipier'
      ? `/courses/${annonce.value.course_uid}/equipiers/${annonce.value.id}/contacter`
      : `/courses/${annonce.value.course_uid}/equipes/${annonce.value.id}/candidater`
    : '',
)
function langues(codes: string[]) {
  return codes.map((c) => nomLangue(c, locale.value)).join(', ')
}
</script>

<template>
  <PageIntrouvable v-if="etat === 'introuvable'" />
  <ProgressSpinner v-else-if="etat === 'chargement' || !annonce" class="mnr-chargement" />
  <article v-else class="mnr-fiche" :data-test="`fiche-${type}`">
    <p v-if="course" class="mnr-retour">
      <RouterLink :to="`/courses/${course.uid}/${type === 'equipier' ? 'equipiers' : 'equipes'}`">
        {{ t('commun.retour_vers', { page: course.nom }) }}
      </RouterLink>
    </p>
    <Message v-if="annonce.est_auteur && !annonce.listee" severity="info" data-test="apercu">
      {{ t('fiche.apercu') }}
    </Message>

    <header class="mnr-fiche-entete">
      <template v-if="equipier">
        <LogoCourse :nom="equipier.profil.pseudo" :logo="equipier.profil.photo_url" :taille="96" />
        <div>
          <h1>{{ equipier.profil.pseudo }}</h1>
          <p>{{ referentiels.libelle('sexes', equipier.profil.sexe) }}</p>
          <p>{{ langues(equipier.profil.langues) }}</p>
        </div>
      </template>
      <template v-else-if="equipe">
        <LogoCourse :nom="equipe.profil.nom" :logo="equipe.profil.logo_url" :taille="96" />
        <div>
          <h1>{{ equipe.profil.nom }}</h1>
          <p v-if="equipe.en_formation" data-test="badge-formation">
            <Tag :value="t('formation.badge')" severity="warn" />
            <small class="mnr-doux"> {{ t('formation.aide') }}</small>
          </p>
          <p>
            {{
              [equipe.profil.ville, equipe.profil.region, nomPays(equipe.profil.pays, locale)]
                .filter(Boolean)
                .join(', ')
            }}
          </p>
          <p v-if="equipe.profil.nom_capitaine_public">
            {{ t('fiche.capitaine', { nom: equipe.profil.nom_capitaine_public }) }}
          </p>
          <p v-if="equipe.profil.site_web">
            <a :href="equipe.profil.site_web" target="_blank" rel="noopener nofollow">{{
              t('fiche.site_web')
            }}</a>
          </p>
        </div>
      </template>
    </header>

    <div class="mnr-actions-fiche" data-test="actions">
      <DialogueSuspendre
        v-if="annonce.est_proprietaire_course && !annonce.est_auteur"
        :id="annonce.id"
        :uid="annonce.course_uid"
        :type="type"
        @suspendue="charger"
      />
      <Button
        v-if="annonce.est_auteur"
        as="router-link"
        :to="`/moi/annonces/${type}/${annonce.id}`"
        :label="t('annonce.modifier')"
        data-test="modifier"
      />
      <template v-else>
        <Button
          v-if="!close"
          as="router-link"
          :to="lienContact"
          :label="type === 'equipier' ? t('liste.contacter') : t('liste.candidater')"
          data-test="contacter"
        />
        <template v-else>
          <Button
            :label="type === 'equipier' ? t('liste.contacter') : t('liste.candidater')"
            disabled
            data-test="contacter-desactive"
          />
          <small>{{ t('course.inscriptions_closes') }}</small>
        </template>
        <BoutonSignaler
          :id="annonce.id"
          :type="type === 'equipier' ? 'annonce_equipier' : 'annonce_equipe'"
          :libelle="t('signalement.signaler_annonce')"
        />
        <BoutonSignaler
          :id="(equipier ?? equipe)!.profil.id"
          :type="type === 'equipier' ? 'profil_equipier' : 'profil_equipe'"
          :libelle="t('signalement.signaler_profil')"
        />
      </template>
    </div>

    <section class="mnr-bloc">
      <h2>{{ course ? t('fiche.pour_course', { course: course.nom }) : t('fiche.annonce') }}</h2>
      <dl>
        <template v-if="equipe">
          <dt>{{ t('annonce.champ.places') }}</dt>
          <dd data-test="places">{{ equipe.places }}</dd>
        </template>
        <dt>{{ t('annonce.categories') }}</dt>
        <dd>
          <span class="mnr-tags">
            <Tag v-for="c in annonce.categories" :key="c.id" :value="c.nom" severity="secondary" />
            <span v-if="!annonce.categories.length">{{ t('liste.sans_preference') }}</span>
          </span>
        </dd>
        <template v-if="equipier">
          <dt>{{ t('fiche.categories_possibles') }}</dt>
          <dd data-test="categories-possibles">
            {{ equipier.categories_possibles.map((c) => c.nom).join(', ') || t('fiche.aucune') }}
          </dd>
        </template>
        <template v-if="equipe">
          <dt>{{ t('annonce.champ.sexe_recherche') }}</dt>
          <dd>{{ referentiels.libelle('sexes_recherches', equipe.sexe_recherche) }}</dd>
        </template>
        <dt>{{ t('annonce.champ.objectif') }}</dt>
        <dd>{{ referentiels.libelle('objectifs', annonce.objectif) }}</dd>
        <template v-if="annonce.participations_course">
          <dt>{{ t('annonce.champ.participations') }}</dt>
          <dd>{{ referentiels.libelle('participations', annonce.participations_course) }}</dd>
        </template>
        <template v-if="annonce.meilleur_temps">
          <dt>{{ t('annonce.champ.meilleur_temps') }}</dt>
          <dd>{{ annonce.meilleur_temps }}</dd>
        </template>
      </dl>
      <p v-if="annonce.message" class="mnr-texte">{{ annonce.message }}</p>
    </section>

    <section class="mnr-bloc">
      <h2>{{ equipier ? t('fiche.profil_sportif') : t('fiche.l_equipe') }}</h2>
      <dl v-if="equipier">
        <dt>{{ t('profil.champ.pratiques') }}</dt>
        <dd>
          {{
            equipier.profil.pratiques.map((p) => referentiels.libelle('pratiques', p)).join(', ')
          }}
        </dd>
        <dt>{{ t('profil.champ.niveau') }}</dt>
        <dd>{{ referentiels.libelle('niveaux', equipier.profil.niveau) }}</dd>
        <dt>{{ t('profil.champ.patins') }}</dt>
        <dd>{{ referentiels.libelle('patins', equipier.profil.patins) }}</dd>
        <template v-if="equipier.profil.club">
          <dt>{{ t('profil.champ.club') }}</dt>
          <dd>{{ equipier.profil.club }}</dd>
        </template>
        <template v-if="equipier.profil.experience_endurance">
          <dt>{{ t('profil.champ.experience') }}</dt>
          <dd>{{ referentiels.libelle('experiences', equipier.profil.experience_endurance) }}</dd>
        </template>
      </dl>
      <dl v-else-if="equipe">
        <dt>{{ t('profil.champ.langues_acceptees') }}</dt>
        <dd>{{ langues(equipe.profil.langues_acceptees) }}</dd>
        <dt>{{ t('profil.champ.pratiques') }}</dt>
        <dd>
          {{ equipe.profil.pratiques.map((p) => referentiels.libelle('pratiques', p)).join(', ') }}
        </dd>
        <dt>{{ t('profil.champ.niveau') }}</dt>
        <dd>{{ referentiels.libelle('niveaux', equipe.profil.niveau) }}</dd>
        <template v-if="equipe.profil.experience_endurance">
          <dt>{{ t('profil.champ.experience') }}</dt>
          <dd>{{ referentiels.libelle('experiences', equipe.profil.experience_endurance) }}</dd>
        </template>
      </dl>
      <template
        v-for="(texte, cle) in {
          courses_passees: (equipier ?? equipe)!.profil.courses_passees,
          presentation: (equipier ?? equipe)!.profil.presentation,
        }"
        :key="cle"
      >
        <template v-if="texte">
          <h3>
            {{
              cle === 'presentation'
                ? t('profil.champ.presentation')
                : t('profil.champ.courses_passees')
            }}
          </h3>
          <p class="mnr-texte">{{ texte }}</p>
        </template>
      </template>
    </section>
  </article>
</template>

<style scoped>
.mnr-fiche {
  max-width: 760px;
}
.mnr-retour {
  margin-top: 0;
}
.mnr-fiche-entete {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: flex-start;
}
.mnr-fiche-entete h1 {
  margin: 0 0 4px;
}
.mnr-fiche-entete p {
  margin: 2px 0;
  color: var(--mnr-texte-doux);
}
.mnr-actions-fiche {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 16px 0;
}
.mnr-actions-fiche :deep(a) {
  text-decoration: none;
}
.mnr-bloc {
  margin-bottom: 16px;
  padding: 16px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-bloc h2 {
  margin: 0 0 10px;
  font-size: 1.1rem;
}
.mnr-bloc h3 {
  margin: 12px 0 4px;
  font-size: 1rem;
}
dl {
  display: grid;
  grid-template-columns: minmax(120px, auto) 1fr;
  gap: 6px 14px;
  margin: 0;
}
dt {
  color: var(--mnr-texte-doux);
}
dd {
  margin: 0;
}
.mnr-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.mnr-texte {
  white-space: pre-line;
  margin: 10px 0 0;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
