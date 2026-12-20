<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import RadioButton from 'primevue/radiobutton'
import Textarea from 'primevue/textarea'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import {
  annonceVide,
  appliquerPreremplissage,
  type Eligibilite,
  type FormulaireAnnonce,
} from '@/annonces/types'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import FormAnnonce from '@/components/annonces/FormAnnonce.vue'
import FormProfilEquipe from '@/components/profils/FormProfilEquipe.vue'
import FormProfilEquipier from '@/components/profils/FormProfilEquipier.vue'
import type { CoursePublic } from '@/courses/types'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import { messageModeration } from '@/moderation'
import { corpsEquipe, corpsEquipier, equipeVide, equipierVide } from '@/profils/types'
import { useAuthStore } from '@/stores/auth'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

/**
 * Candidature en une etape (fiche 2.9) : compte, profil, annonce et message en un seul
 * formulaire, puis code recu par e-mail saisi sur la meme page (sans changer de route).
 */
type Etat = components['schemas']['EtatCandidatureOut']
const { t } = useI18n()
const route = useRoute()
const auth = useAuthStore()

const typeCible = computed(
  () => route.meta.typeCandidature as 'annonce_equipe' | 'annonce_equipier',
)
const idCible = computed(() => Number(route.params.id))
const etat = ref<Etat | null>(null)
const course = ref<CoursePublic | null>(null)
const introuvable = ref(false)

const email = ref('')
const majeur = ref(false)
const accepteCgu = ref(false)
const profilEquipier = ref(equipierVide())
const profilEquipe = ref(equipeVide())
/** Photo (equipier) ou logo (equipe) du profil cree par la candidature. */
const photo = ref<File | null>(null)
const logo = ref<File | null>(null)
const equipeChoisie = ref<number | 'nouvelle' | null>(null)
const annonce = ref<FormulaireAnnonce>({ ...annonceVide(), publique: false })
const message = ref('')
const eligibilite = ref<Eligibilite[] | null>(null)
const erreurs = ref<Record<string, string>>({})
const refus = ref<string | null>(null)
const envoi = ref(false)
const etape = ref<'formulaire' | 'code' | 'envoye'>('formulaire')
const code = ref('')
const conversationId = ref<number | null>(null)
const codeRenvoye = ref(false)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)

async function chargerEtat() {
  const query =
    typeCible.value === 'annonce_equipe'
      ? { annonce_equipe: idCible.value }
      : {
          annonce_equipier: idCible.value,
          profil_equipe: typeof equipeChoisie.value === 'number' ? equipeChoisie.value : undefined,
        }
  const { data } = await api.GET('/api/v1/candidatures/etat', { params: { query } })
  if (!data) {
    introuvable.value = true
    return
  }
  etat.value = data
  annonce.value = appliquerPreremplissage(
    { ...annonceVide(), publique: false },
    data.preremplissage,
  )
  if (data.cote === 'equipe' && equipeChoisie.value === null && data.profils_equipe.length === 1) {
    equipeChoisie.value = data.profils_equipe[0]!.id
  }
}

onMounted(async () => {
  await chargerEtat()
  if (!etat.value) return
  const reponse = await api.GET('/api/v1/courses/{uid}', {
    params: { path: { uid: etat.value.cible.course_uid } },
  })
  course.value = reponse.data ?? null
  if (
    etat.value.cote === 'equipier' &&
    etat.value.etat !== 'anonyme' &&
    etat.value.etat !== 'sans_profil'
  ) {
    const elig = await api.GET('/api/v1/courses/{uid}/eligibilite/moi', {
      params: { path: { uid: etat.value.cible.course_uid } },
    })
    eligibilite.value = elig.data ?? []
  }
})

watch(equipeChoisie, (valeur, ancienne) => {
  if (ancienne !== null && typeof valeur === 'number') void chargerEtat()
})

// Equipier sans profil : eligibilite calculee des que date, sexe et patins sont saisis.
watch(
  () => [
    profilEquipier.value.date_naissance,
    profilEquipier.value.sexe,
    profilEquipier.value.patins,
  ],
  async ([naissance, sexe, patins]) => {
    if (!etat.value || etat.value.cote !== 'equipier' || !naissance || !sexe || !patins) return
    const { data } = await api.POST('/api/v1/courses/{uid}/eligibilite', {
      params: { path: { uid: etat.value.cible.course_uid } },
      body: { date_naissance: naissance, sexe: sexe as 'H' | 'F', patins: patins as 'quad' },
    })
    eligibilite.value = data ?? null
  },
)

const montrerCompte = computed(() => etat.value?.etat === 'anonyme')
const montrerProfil = computed(() => {
  if (!etat.value) return false
  if (etat.value.etat === 'anonyme' || etat.value.etat === 'sans_profil') return true
  return etat.value.cote === 'equipe' && equipeChoisie.value === 'nouvelle'
})
const montrerAnnonce = computed(() => !!etat.value && etat.value.etat !== 'pret')

/** Erreurs d'un bloc (« profil_equipier.pseudo » -> « pseudo »). */
function erreursDe(prefixe: string) {
  const resultat: Record<string, string> = {}
  for (const [cle, texte] of Object.entries(erreurs.value)) {
    if (cle.startsWith(`${prefixe}.`)) resultat[cle.slice(prefixe.length + 1)] = texte
  }
  return resultat
}

function erreursDeReponse(erreur: unknown) {
  const resultat: Record<string, string> = {}
  const detail = (erreur as { detail?: unknown })?.detail
  if (Array.isArray(detail)) {
    for (const e of detail as { loc: string[]; msg: string }[]) {
      resultat[String(e.loc[e.loc.length - 1])] ??= e.msg
    }
  }
  return resultat
}

function libelleRefus(code: string) {
  const libelles: Record<string, string> = {
    course_fermee: t('candidature.refus.course_fermee'),
    meme_compte: t('candidature.refus.meme_compte'),
    bloque: t('candidature.refus.impossible'),
    compte_banni: t('candidature.refus.impossible'),
    annonce_suspendue: t('candidature.refus.impossible'),
    conversation_refusee: t('candidature.refus.conversation_refusee'),
    limite_atteinte: t('candidature.refus.limite'),
  }
  return libelles[code] ?? t('candidature.refus.impossible')
}

async function envoyer() {
  if (!etat.value) return
  erreurs.value = {}
  refus.value = null
  envoi.value = true
  const cote = etat.value.cote
  const corps: Record<string, unknown> = {
    cible: { type: typeCible.value, id: idCible.value },
    message: message.value,
    turnstile_token: turnstile.value,
  }
  if (montrerCompte.value) {
    corps.compte = {
      email: email.value,
      certifie_majeur: majeur.value,
      accepte_cgu: accepteCgu.value,
    }
  }
  if (montrerProfil.value) {
    if (cote === 'equipier') corps.profil_equipier = corpsEquipier(profilEquipier.value)
    else corps.profil_equipe = corpsEquipe(profilEquipe.value)
  }
  if (cote === 'equipe' && typeof equipeChoisie.value === 'number') {
    corps.profil_equipe_id = equipeChoisie.value
  }
  if (montrerAnnonce.value) {
    corps.annonce = {
      ...annonce.value,
      participations_course: annonce.value.participations_course ?? '',
    }
  }
  // multipart : une partie JSON « donnees » et l'image facultative (fiche 2.9)
  const formulaire = new FormData()
  formulaire.append('donnees', JSON.stringify(corps))
  if (montrerProfil.value) {
    if (cote === 'equipier' && photo.value) formulaire.append('photo', photo.value)
    if (cote === 'equipe' && logo.value) formulaire.append('logo', logo.value)
  }
  try {
    const { data, error, response } = await api.POST('/api/v1/candidatures', {
      body: formulaire as unknown as { donnees: components['schemas']['CandidatureIn'] },
    })
    if (response.status === 201 && data) {
      conversationId.value = data.conversation_id ?? null
      etape.value = 'envoye'
    } else if (response.status === 202) {
      etape.value = 'code'
    } else if (response.status === 409) {
      refus.value = libelleRefus((error as unknown as { code?: string })?.code ?? '')
    } else if (messageModeration(error, t)) {
      refus.value = messageModeration(error, t)
    } else {
      erreurs.value = erreursDeReponse(error)
    }
  } finally {
    envoi.value = false
    widget.value?.reinitialiser()
  }
}

async function confirmer() {
  envoi.value = true
  erreurs.value = {}
  try {
    const { response } = await api.POST('/api/v1/candidatures/code', { body: { code: code.value } })
    if (response.ok) {
      etape.value = 'envoye'
      await auth.chargerSession()
    } else erreurs.value = { code: t('commun.code_invalide') }
  } finally {
    envoi.value = false
  }
}

async function renvoyer() {
  await api.POST('/api/v1/candidatures/code/renvoyer')
  codeRenvoye.value = true
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!etat" class="mnr-chargement" />
  <section v-else class="mnr-candidature" data-test="candidature">
    <p>
      <RouterLink :to="`/courses/${etat.cible.course_uid}`">
        {{ t('commun.retour_vers', { page: etat.cible.course_nom }) }}
      </RouterLink>
    </p>
    <h1>
      {{
        etat.cote === 'equipier' ? t('candidature.titre_equipier') : t('candidature.titre_equipe')
      }}
    </h1>
    <p class="mnr-cible" data-test="cible">
      <strong>{{ etat.cible.nom }}</strong>
      <span v-if="etat.cible.places !== null && etat.cible.places !== undefined">
        · {{ t('liste.places', { n: etat.cible.places }, etat.cible.places) }}
      </span>
      <span v-if="etat.cible.categories.length"> · {{ etat.cible.categories.join(', ') }}</span>
    </p>

    <Message v-if="etape === 'envoye'" severity="success" data-test="envoye">
      {{ t('candidature.envoye', { nom: etat.cible.nom }) }}
      <RouterLink v-if="conversationId" :to="`/moi/messages/${conversationId}`">
        {{ t('candidature.voir_conversation') }}
      </RouterLink>
    </Message>

    <div v-else-if="etape === 'code'" class="mnr-code" data-test="etape-code">
      <p>{{ t('candidature.code_envoye', { email: email }) }}</p>
      <div class="mnr-champ">
        <label for="cand-code">{{ t('commun.code') }}</label>
        <InputText id="cand-code" v-model="code" autocomplete="one-time-code" data-test="code" />
        <small v-if="erreurs.code" class="mnr-erreur">{{ erreurs.code }}</small>
      </div>
      <div class="mnr-boutons">
        <Button
          :label="t('commun.valider')"
          :loading="envoi"
          data-test="valider-code"
          @click="confirmer"
        />
        <Button :label="t('connexion.nouveau_code')" text @click="renvoyer" />
        <Button
          :label="t('candidature.modifier_adresse')"
          text
          data-test="modifier-adresse"
          @click="etape = 'formulaire'"
        />
      </div>
      <small v-if="codeRenvoye">{{ t('candidature.code_renvoye') }}</small>
    </div>

    <Message v-else-if="etat.raison_refus" severity="warn" data-test="refus">
      {{ libelleRefus(etat.raison_refus) }}
    </Message>

    <form v-else novalidate class="mnr-form-candidature" @submit.prevent="envoyer">
      <Message v-if="etat.conversation_id" severity="info">
        {{ t('candidature.deja_en_contact') }}
        <RouterLink :to="`/moi/messages/${etat.conversation_id}`">{{
          t('candidature.voir_conversation')
        }}</RouterLink>
      </Message>
      <p class="mnr-aide">{{ t('candidature.email_jamais_montre') }}</p>

      <fieldset v-if="montrerCompte" data-test="bloc-compte">
        <legend>{{ t('candidature.votre_compte') }}</legend>
        <div class="mnr-champ">
          <label for="cand-email">{{ t('commun.email') }}</label>
          <InputText
            id="cand-email"
            v-model="email"
            type="email"
            autocomplete="email"
            data-test="email"
          />
          <small v-if="erreurs['compte.email']" class="mnr-erreur">{{
            erreurs['compte.email']
          }}</small>
        </div>
        <label class="mnr-case-a-cocher">
          <Checkbox v-model="majeur" binary input-id="cand-majeur" data-test="majeur" />
          {{ t('inscription.majeur') }}
        </label>
        <small v-if="erreurs['compte.certifie_majeur']" class="mnr-erreur">
          {{ erreurs['compte.certifie_majeur'] }}
        </small>
        <label class="mnr-case-a-cocher">
          <Checkbox v-model="accepteCgu" binary input-id="cand-cgu" data-test="accepte-cgu" />
          <i18n-t keypath="legal.j_accepte" tag="span">
            <template #cgu
              ><RouterLink to="/cgu" target="_blank">{{ t('pied.cgu') }}</RouterLink></template
            >
            <template #confidentialite>
              <RouterLink to="/confidentialite" target="_blank">{{
                t('legal.politique')
              }}</RouterLink>
            </template>
          </i18n-t>
        </label>
        <small v-if="erreurs['compte.accepte_cgu']" class="mnr-erreur">{{
          erreurs['compte.accepte_cgu']
        }}</small>
      </fieldset>

      <fieldset
        v-if="etat.cote === 'equipe' && etat.profils_equipe.length"
        data-test="choix-equipe"
      >
        <legend>{{ t('annonce.quelle_equipe') }}</legend>
        <label v-for="p in etat.profils_equipe" :key="p.id" class="mnr-case-a-cocher">
          <RadioButton v-model="equipeChoisie" :value="p.id" />
          {{ p.nom }}
        </label>
        <label class="mnr-case-a-cocher">
          <RadioButton v-model="equipeChoisie" value="nouvelle" />
          {{ t('annonce.creer_equipe') }}
        </label>
      </fieldset>

      <template v-if="montrerProfil">
        <FormProfilEquipier
          v-if="etat.cote === 'equipier'"
          v-model="profilEquipier"
          v-model:image="photo"
          :erreurs="erreursDe('profil_equipier')"
          :erreur-image="erreursDe('profil_equipier').photo"
          integre
        />
        <FormProfilEquipe
          v-else
          v-model="profilEquipe"
          v-model:image="logo"
          :erreurs="erreursDe('profil_equipe')"
          :erreur-image="erreursDe('profil_equipe').logo"
          integre
        />
      </template>

      <FormAnnonce
        v-if="montrerAnnonce && course"
        v-model="annonce"
        :course="course"
        :type="etat.cote"
        :eligibilite="eligibilite"
        :erreurs="erreursDe('annonce')"
        integre
      />

      <div class="mnr-champ">
        <label for="cand-message">{{ t('candidature.message') }}</label>
        <Textarea id="cand-message" v-model="message" rows="6" auto-resize data-test="message" />
        <small v-if="erreurs.message" class="mnr-erreur">{{ erreurs.message }}</small>
      </div>
      <TurnstileWidget ref="widget" v-model="turnstile" />
      <Message v-if="refus" severity="warn" data-test="refus-envoi">{{ refus }}</Message>
      <Button
        type="submit"
        :label="t('candidature.envoyer')"
        :loading="envoi"
        data-test="envoyer"
      />
    </form>
  </section>
</template>

<style scoped>
.mnr-candidature {
  max-width: 680px;
}
.mnr-cible {
  color: var(--mnr-texte-doux);
}
.mnr-form-candidature,
.mnr-code {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-items: flex-start;
}
.mnr-form-candidature > * {
  width: 100%;
}
.mnr-form-candidature > button {
  width: auto;
}
fieldset {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0;
  padding: 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
legend {
  font-weight: 600;
  padding: 0 6px;
}
.mnr-case-a-cocher {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mnr-boutons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
