<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import Textarea from 'primevue/textarea'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import LogoCourse from '@/components/courses/LogoCourse.vue'
import BoutonSignaler from '@/components/moderation/BoutonSignaler.vue'
import BlocTransfert from '@/components/messagerie/BlocTransfert.vue'
import { libelleCode, segments } from '@/messagerie/textes'
import { useMessagerieStore } from '@/stores/messagerie'
import { useReferentielsStore } from '@/stores/referentiels'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

type Detail = components['schemas']['ConversationDetail']
type Msg = components['schemas']['MessageOut']

const { t, locale } = useI18n()
const route = useRoute()
const badge = useMessagerieStore()
const referentiels = useReferentielsStore()
const id = computed(() => Number(route.params.id))

const detail = ref<Detail | null>(null)
const messages = ref<Msg[]>([])
const introuvable = ref(false)
const corps = ref('')
const envoi = ref(false)
const erreur = ref('')
const contexteOuvert = ref(true)
const fil = ref<HTMLElement | null>(null)
/** Page de l'API (100 au plus) ; une page pleine laisse supposer des messages plus anciens. */
const PAGE = 100
const plusAnciens = ref(false)
const chargementAnciens = ref(false)
let minuterie: ReturnType<typeof setInterval> | null = null

const nomAutre = computed(() => {
  const autre = detail.value?.autre
  if (!autre || autre.membre_supprime) return t('messagerie.membre_supprime')
  return autre.equipe?.nom ?? autre.equipier?.pseudo ?? ''
})
const imageAutre = computed(
  () => detail.value?.autre.equipe?.logo_url ?? detail.value?.autre.equipier?.photo_url ?? null,
)
const lienFiche = computed(() => {
  const d = detail.value
  if (!d) return null
  if (d.autre.annonce_equipe) return `/courses/${d.course.uid}/equipes/${d.autre.annonce_equipe.id}`
  if (d.autre.annonce_equipier)
    return `/courses/${d.course.uid}/equipiers/${d.autre.annonce_equipier.id}`
  return null
})

async function chargerDetail() {
  const { data } = await api.GET('/api/v1/messagerie/conversations/{id}', {
    params: { path: { id: id.value } },
  })
  if (data) detail.value = data
  else introuvable.value = true
}

/**
 * Derniers messages. Un nouveau message se reconnait a l'id du dernier, pas au nombre (plafonne
 * par la page) ; les messages plus anciens deja charges sont conserves.
 */
async function chargerMessages(defiler = false) {
  const { data } = await api.GET('/api/v1/messagerie/conversations/{id}/messages', {
    params: { path: { id: id.value }, query: { limite: PAGE } },
  })
  if (!data) return
  const recents = [...data].reverse()
  const premier = messages.value.length === 0
  if (premier) plusAnciens.value = data.length === PAGE
  const changement = recents.at(-1)?.id !== messages.value.at(-1)?.id
  const debut = recents[0]?.id ?? Infinity
  messages.value = [...messages.value.filter((m) => m.id < debut), ...recents]
  if (changement) {
    await api.POST('/api/v1/messagerie/conversations/{id}/lu', {
      params: { path: { id: id.value } },
    })
    void badge.rafraichir()
    if (defiler || changement) {
      await nextTick()
      fil.value?.scrollTo({ top: fil.value.scrollHeight })
    }
  }
}

async function chargerAnciens() {
  const premier = messages.value[0]
  if (!premier) return
  chargementAnciens.value = true
  try {
    const { data } = await api.GET('/api/v1/messagerie/conversations/{id}/messages', {
      params: { path: { id: id.value }, query: { limite: PAGE, avant: premier.id } },
    })
    if (!data) return
    plusAnciens.value = data.length === PAGE
    const hauteur = fil.value?.scrollHeight ?? 0
    messages.value = [...[...data].reverse(), ...messages.value]
    await nextTick()
    // Garde a l'ecran le message qui y etait.
    if (fil.value) fil.value.scrollTop += fil.value.scrollHeight - hauteur
  } finally {
    chargementAnciens.value = false
  }
}

async function charger() {
  introuvable.value = false
  detail.value = null
  messages.value = []
  plusAnciens.value = false
  await chargerDetail()
  if (detail.value) await chargerMessages(true)
}

watch(id, charger)
onMounted(() => {
  void referentiels.charger()
  void charger()
  minuterie = setInterval(() => {
    if (document.visibilityState === 'visible' && detail.value) {
      void chargerMessages()
      void chargerDetail()
    }
  }, 30_000)
})
onBeforeUnmount(() => {
  if (minuterie) clearInterval(minuterie)
})

async function envoyer() {
  if (!corps.value.trim()) return
  envoi.value = true
  erreur.value = ''
  try {
    const { error, response } = await api.POST('/api/v1/messagerie/conversations/{id}/messages', {
      params: { path: { id: id.value } },
      body: { corps: corps.value },
    })
    if (response.ok) {
      corps.value = ''
      await chargerMessages(true)
    } else erreur.value = libelleCode((error as unknown as { code?: string })?.code, t)
  } finally {
    envoi.value = false
  }
}

function raccourci(evenement: KeyboardEvent) {
  if (evenement.key === 'Enter' && (evenement.ctrlKey || evenement.metaKey)) {
    evenement.preventDefault()
    void envoyer()
  }
}

type Action =
  'accepter' | 'annuler-acceptation' | 'refuser' | 'archiver' | 'desarchiver' | 'bloquer'
async function agir(action: Action) {
  const confirmations: Partial<Record<Action, string>> = {
    accepter: t('messagerie.confirmer.accepter'),
    refuser: t('messagerie.confirmer.refuser'),
    bloquer: t('messagerie.confirmer.bloquer'),
  }
  if (confirmations[action] && !window.confirm(confirmations[action])) return
  erreur.value = ''
  const chemin =
    `/api/v1/messagerie/conversations/{id}/${action}` as '/api/v1/messagerie/conversations/{id}/accepter'
  const { data, error } = await api.POST(chemin, { params: { path: { id: id.value } } })
  if (data) detail.value = data
  else erreur.value = libelleCode((error as unknown as { code?: string })?.code, t)
}

function heure(iso: string) {
  return new Intl.DateTimeFormat(locale.value, { dateStyle: 'short', timeStyle: 'short' }).format(
    new Date(iso),
  )
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!detail" class="mnr-chargement" />
  <section v-else class="mnr-conversation" data-test="fil">
    <p>
      <RouterLink to="/moi/messages">{{
        t('commun.retour_vers', { page: t('messagerie.titre') })
      }}</RouterLink>
    </p>
    <header class="mnr-entete-fil">
      <LogoCourse :nom="nomAutre" :logo="imageAutre" :taille="48" />
      <div>
        <h1>{{ nomAutre }}</h1>
        <small class="mnr-doux">{{ detail.course.nom }}</small>
      </div>
      <div class="mnr-menu">
        <Button
          v-if="!detail.archivee"
          :label="t('messagerie.archiver')"
          size="small"
          text
          @click="agir('archiver')"
        />
        <Button
          v-else
          :label="t('messagerie.desarchiver')"
          size="small"
          text
          @click="agir('desarchiver')"
        />
        <Button
          v-if="!detail.a_bloque && !detail.autre.membre_supprime"
          :label="t('messagerie.bloquer')"
          size="small"
          text
          severity="danger"
          data-test="bloquer"
          @click="agir('bloquer')"
        />
      </div>
    </header>

    <details
      v-if="!detail.autre.membre_supprime"
      class="mnr-contexte"
      :open="contexteOuvert"
      @toggle="contexteOuvert = ($event.target as HTMLDetailsElement).open"
    >
      <summary>{{ t('messagerie.contexte') }}</summary>
      <dl v-if="detail.autre.equipier">
        <dt>{{ t('profil.champ.sexe') }}</dt>
        <dd>{{ referentiels.libelle('sexes', detail.autre.equipier.sexe) }}</dd>
        <dt>{{ t('profil.champ.niveau') }}</dt>
        <dd>{{ referentiels.libelle('niveaux', detail.autre.equipier.niveau) }}</dd>
        <dt>{{ t('profil.champ.patins') }}</dt>
        <dd>{{ referentiels.libelle('patins', detail.autre.equipier.patins) }}</dd>
        <template v-if="detail.autre.annonce_equipier">
          <dt>{{ t('fiche.categories_possibles') }}</dt>
          <dd>
            {{
              detail.autre.annonce_equipier.categories_possibles.map((c) => c.nom).join(', ') ||
              t('fiche.aucune')
            }}
          </dd>
        </template>
      </dl>
      <dl v-else-if="detail.autre.equipe">
        <dt>{{ t('profil.champ.niveau') }}</dt>
        <dd>{{ referentiels.libelle('niveaux', detail.autre.equipe.niveau) }}</dd>
        <template v-if="detail.places_restantes !== null">
          <dt>{{ t('annonce.champ.places') }}</dt>
          <dd data-test="places-restantes">{{ detail.places_restantes }}</dd>
        </template>
        <template v-if="detail.autre.annonce_equipe">
          <dt>{{ t('annonce.categories') }}</dt>
          <dd>
            {{
              detail.autre.annonce_equipe.categories.map((c) => c.nom).join(', ') ||
              t('liste.sans_preference')
            }}
          </dd>
        </template>
      </dl>
      <RouterLink v-if="lienFiche" :to="lienFiche">{{ t('liste.voir_fiche') }}</RouterLink>
    </details>

    <!-- Double acceptation (fiche 3.1) -->
    <div class="mnr-acceptation" data-test="acceptation">
      <Message v-if="detail.statut === 'conclue'" severity="success" data-test="conclue">
        {{ t('messagerie.conclue') }}
        <small>{{ t('messagerie.aide_correction') }}</small>
      </Message>
      <BlocTransfert
        v-if="detail.statut === 'conclue' && detail.mon_role === 'equipier'"
        :conversation="detail.id"
        @transmis="chargerMessages(true)"
      />
      <Message v-else-if="detail.statut === 'refusee'" severity="secondary" data-test="refusee">
        {{ t('messagerie.refusee') }}
      </Message>
      <template v-else>
        <Message
          v-if="detail.l_autre_a_accepte && !detail.j_ai_accepte"
          severity="info"
          data-test="proposition"
        >
          {{
            detail.mon_role === 'equipier'
              ? t('messagerie.proposition_equipe', { nom: nomAutre })
              : t('messagerie.proposition_equipier', { nom: nomAutre })
          }}
        </Message>
        <p v-if="detail.j_ai_accepte" data-test="attente">
          {{ t('messagerie.vous_avez_accepte', { nom: nomAutre }) }}
          <Button
            :label="t('messagerie.annuler_acceptation')"
            size="small"
            text
            data-test="annuler"
            @click="agir('annuler-acceptation')"
          />
        </p>
        <div class="mnr-boutons">
          <Button
            v-if="!detail.j_ai_accepte"
            :label="
              detail.mon_role === 'equipe'
                ? t('messagerie.accepter_equipe')
                : t('messagerie.accepter_equipier')
            "
            :disabled="!detail.peut_accepter.possible"
            data-test="accepter"
            @click="agir('accepter')"
          />
          <Button
            :label="t('messagerie.refuser')"
            severity="secondary"
            outlined
            :disabled="!detail.peut_refuser.possible"
            data-test="refuser"
            @click="agir('refuser')"
          />
        </div>
        <small
          v-if="!detail.j_ai_accepte && !detail.peut_accepter.possible"
          class="mnr-doux"
          data-test="raison-accepter"
        >
          {{ libelleCode(detail.peut_accepter.code, t) }}
          <RouterLink
            v-if="detail.peut_accepter.code === 'annonce_equipe_requise'"
            :to="`/courses/${detail.course.uid}/publier/equipe`"
          >
            {{ t('liste.publier_equipe') }}
          </RouterLink>
        </small>
      </template>
    </div>

    <ol ref="fil" class="mnr-messages" data-test="messages">
      <li v-if="plusAnciens" class="mnr-plus-anciens">
        <Button
          :label="t('messagerie.plus_anciens')"
          :loading="chargementAnciens"
          size="small"
          text
          data-test="plus-anciens"
          @click="chargerAnciens"
        />
      </li>
      <li v-for="m in messages" :key="m.id" :class="{ moi: m.moi }" data-test="message">
        <div class="mnr-bulle">
          <p class="mnr-texte">
            <template v-for="(s, i) in segments(m.corps)" :key="i">
              <a v-if="s.lien" :href="s.lien" target="_blank" rel="nofollow noopener">{{
                s.texte
              }}</a>
              <template v-else>{{ s.texte }}</template>
            </template>
          </p>
          <p v-if="m.piece_jointe_ignoree" class="mnr-doux">{{ t('messagerie.piece_jointe') }}</p>
          <small class="mnr-meta">
            <span v-if="m.auteur_supprime">{{ t('messagerie.membre_supprime') }} · </span>
            <span
              v-if="m.source === 'email'"
              class="mnr-email"
              :title="t('messagerie.par_email')"
              :aria-label="t('messagerie.par_email')"
            ></span>
            {{ heure(m.cree_le) }}
          </small>
          <BoutonSignaler v-if="!m.moi && !m.auteur_supprime" :id="m.id" type="message" />
        </div>
      </li>
    </ol>

    <form v-if="detail.statut !== 'refusee'" class="mnr-saisie" @submit.prevent="envoyer">
      <Textarea
        v-model="corps"
        rows="3"
        auto-resize
        :disabled="!detail.peut_ecrire.possible"
        :placeholder="t('messagerie.votre_message')"
        data-test="saisie"
        @keydown="raccourci"
      />
      <div class="mnr-saisie-bas">
        <small class="mnr-doux">
          {{
            detail.peut_ecrire.possible
              ? t('messagerie.aide_email')
              : libelleCode(detail.peut_ecrire.code, t)
          }}
        </small>
        <Button
          type="submit"
          :label="t('messagerie.envoyer')"
          :loading="envoi"
          :disabled="!detail.peut_ecrire.possible"
          data-test="envoyer"
        />
      </div>
    </form>
    <Message v-if="erreur" severity="error" data-test="erreur">{{ erreur }}</Message>
  </section>
</template>

<style scoped>
.mnr-conversation {
  max-width: 760px;
}
.mnr-entete-fil {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}
.mnr-entete-fil h1 {
  margin: 0;
  font-size: 1.3rem;
}
.mnr-menu {
  margin-left: auto;
  display: flex;
  flex-wrap: wrap;
}
.mnr-contexte {
  margin: 12px 0;
  padding: 10px 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-contexte summary {
  cursor: pointer;
  font-weight: 600;
}
.mnr-contexte dl {
  display: grid;
  grid-template-columns: minmax(90px, 40%) 1fr;
  gap: 4px 12px;
}
.mnr-contexte dt {
  color: var(--mnr-texte-doux);
}
.mnr-contexte dd {
  margin: 0;
}
.mnr-acceptation {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 12px 0;
}
.mnr-acceptation p {
  margin: 0;
}
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mnr-messages {
  list-style: none;
  margin: 0;
  padding: 8px 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 60vh;
  overflow-y: auto;
}
.mnr-messages li {
  display: flex;
}
.mnr-messages li.moi {
  justify-content: flex-end;
}
.mnr-messages li.mnr-plus-anciens {
  justify-content: center;
}
.mnr-bulle {
  max-width: 85%;
  padding: 8px 12px;
  border-radius: 12px;
  background: #f1f3f5;
}
.moi .mnr-bulle {
  background: var(--p-primary-50);
}
.mnr-texte {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.mnr-meta {
  color: var(--mnr-texte-doux);
}
.mnr-email::before {
  content: '✉ ';
}
.mnr-saisie {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}
.mnr-saisie :deep(textarea) {
  width: 100%;
}
.mnr-saisie-bas {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
