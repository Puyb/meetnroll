<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import Tag from 'primevue/tag'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import DialogueSuspendre from '@/components/moderation/DialogueSuspendre.vue'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

type Page = components['schemas']['ModerationCourseOut']
type Element = components['schemas']['ElementModeration']

/** Moderation de ma course (fiche 4.3) : ni auteur de signalement, ni commentaire, ni e-mail. */
const { t } = useI18n()
const route = useRoute()
const uid = route.params.uid as string
const page = ref<Page | null>(null)
const introuvable = ref(false)

async function charger() {
  const { data, response } = await api.GET('/api/v1/courses/{uid}/moderation', {
    params: { path: { uid } },
  })
  if (data) page.value = data
  else if (response.status === 404) introuvable.value = true
}
onMounted(charger)

function annonce(e: Element) {
  return (e.annonce_equipier ?? e.annonce_equipe) as {
    id: number
    profil: { pseudo?: string; nom?: string }
    message?: string
  }
}
function typeDe(e: Element): 'equipier' | 'equipe' {
  return e.type === 'equipe' ? 'equipe' : 'equipier'
}
function nom(e: Element) {
  const a = annonce(e)
  return a.profil.nom ?? a.profil.pseudo ?? ''
}
function libelleMotif(code: string) {
  const libelles: Record<string, string> = {
    spam: t('signalement.motif.spam'),
    contenu_inapproprie: t('signalement.motif.contenu_inapproprie'),
    faux_profil: t('signalement.motif.faux_profil'),
    mineur: t('signalement.motif.mineur'),
    autre: t('signalement.motif.autre'),
  }
  return libelles[code] ?? code
}
function parQui(e: Element) {
  const s = e.suspension ?? e.historique[0]
  if (!s) return ''
  if (s.origine === 'auto_signalements') return t('moderation_course.par_auto')
  if (s.par_moi) return t('moderation_course.par_vous')
  return t('moderation_course.par_admin')
}

async function reviser(e: Element, action: 'lever' | 'maintenir') {
  const note = action === 'maintenir' ? window.prompt(t('moderation_course.note_maintien')) : ''
  if (action === 'maintenir' && note === null) return
  const chemin =
    `/api/v1/courses/{uid}/annonces/{type}/{id}/${action}` as '/api/v1/courses/{uid}/annonces/{type}/{id}/lever'
  await api.POST(chemin, {
    params: { path: { uid, type: e.type, id: annonce(e).id } },
    body: { note: note ?? '' },
  })
  await charger()
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!page" class="mnr-chargement" />
  <section v-else class="mnr-moderation">
    <p>
      <RouterLink :to="`/mes-courses/${uid}`">{{
        t('commun.retour_vers', { page: t('gestion.mes_courses') })
      }}</RouterLink>
    </p>
    <h1>{{ t('moderation_course.titre') }}</h1>
    <p class="mnr-doux">{{ t('moderation_course.intro') }}</p>

    <h2>{{ t('moderation_course.signalees') }}</h2>
    <p v-if="!page.signalees.length" class="mnr-doux">{{ t('moderation_course.rien') }}</p>
    <article
      v-for="e in page.signalees"
      :key="`s-${e.type}-${annonce(e).id}`"
      class="mnr-element"
      data-test="signalee"
    >
      <strong>{{ nom(e) }}</strong>
      <span class="mnr-tags">
        <Tag
          v-for="(n, motif) in e.motifs"
          :key="motif"
          :value="`${libelleMotif(String(motif))} × ${n}`"
          severity="warn"
        />
      </span>
      <div class="mnr-boutons">
        <RouterLink
          :to="`/courses/${uid}/${e.type === 'equipier' ? 'equipiers' : 'equipes'}/${annonce(e).id}`"
          >{{ t('liste.voir_fiche') }}</RouterLink
        >
        <DialogueSuspendre :id="annonce(e).id" :uid="uid" :type="typeDe(e)" @suspendue="charger" />
      </div>
    </article>

    <h2>{{ t('moderation_course.a_examiner') }}</h2>
    <p v-if="!page.a_examiner.length" class="mnr-doux">{{ t('moderation_course.rien') }}</p>
    <article
      v-for="e in page.a_examiner"
      :key="`e-${e.type}-${annonce(e).id}`"
      class="mnr-element"
      data-test="a-examiner"
    >
      <strong>{{ nom(e) }}</strong>
      <small class="mnr-doux">{{
        t('moderation_course.signalements', { n: e.signalements_actifs }, e.signalements_actifs)
      }}</small>
      <div class="mnr-boutons">
        <Button
          :label="t('moderation_course.lever')"
          size="small"
          data-test="lever"
          @click="reviser(e, 'lever')"
        />
        <Button
          :label="t('moderation_course.maintenir')"
          size="small"
          severity="secondary"
          data-test="maintenir"
          @click="reviser(e, 'maintenir')"
        />
      </div>
    </article>

    <h2>{{ t('moderation_course.suspendues') }}</h2>
    <p v-if="!page.suspendues.length" class="mnr-doux">{{ t('moderation_course.rien') }}</p>
    <article
      v-for="e in page.suspendues"
      :key="`h-${e.type}-${annonce(e).id}`"
      class="mnr-element"
      data-test="suspendue"
    >
      <strong>{{ nom(e) }}</strong>
      <small class="mnr-doux"
        >{{
          e.statut === 'suspendue' ? t('moderation_course.active') : t('moderation_course.levee')
        }}
        · {{ parQui(e) }}</small
      >
      <small v-if="e.suspension?.motif" class="mnr-doux">{{ e.suspension.motif }}</small>
      <Button
        v-if="e.suspension?.peut_reviser"
        :label="t('moderation_course.lever')"
        size="small"
        text
        @click="reviser(e, 'lever')"
      />
    </article>
    <Message v-if="page.a_traiter === 0" severity="success" :closable="false">{{
      t('moderation_course.tout_va_bien')
    }}</Message>
  </section>
</template>

<style scoped>
.mnr-moderation {
  max-width: 760px;
}
.mnr-moderation h2 {
  font-size: 1.1rem;
  margin: 24px 0 8px;
}
.mnr-element {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 8px;
  padding: 10px 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-tags,
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
