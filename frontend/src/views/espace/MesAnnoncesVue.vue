<script setup lang="ts">
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import Tag from 'primevue/tag'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { A_CONFIRMER, actionsDisponibles, type Action } from '@/annonces/actions'
import { api, erreursDeChamps } from '@/api/client'
import type { components } from '@/api/schema'
import { formaterDate } from '@/courses/format'

type Groupe = components['schemas']['MesAnnoncesParCourse']
type AnnonceEquipier = components['schemas']['AnnonceEquipierProprietaire']
type AnnonceEquipe = components['schemas']['AnnonceEquipeProprietaire']
type Ligne = {
  type: 'equipier' | 'equipe'
  annonce: AnnonceEquipier | AnnonceEquipe
  titre: string
}

const { t, locale } = useI18n()
const route = useRoute()
const groupes = ref<Groupe[] | null>(null)
// Retour du lancement d'une equipe en formation (fiche 6.2)
const message = ref<{ severite: 'success' | 'error'; texte: string } | null>(
  route.query.lancee ? { severite: 'success', texte: t('formation.lancee') } : null,
)
const rouvrirEquipe = ref<AnnonceEquipe | null>(null)
const places = ref<number | null>(1)

async function charger() {
  const { data } = await api.GET('/api/v1/moi/annonces')
  groupes.value = data ?? []
}
onMounted(charger)

function lignes(groupe: Groupe): Ligne[] {
  return [
    ...groupe.equipiers.map((a) => ({
      type: 'equipier' as const,
      annonce: a,
      titre: t('espace.mon_annonce'),
    })),
    ...groupe.equipes.map((a) => ({ type: 'equipe' as const, annonce: a, titre: a.profil.nom })),
  ]
}

function libelleAction(action: Action, type: Ligne['type']) {
  const libelles: Record<Action, string> = {
    modifier: t('espace.action.modifier'),
    publier: t('espace.action.publier'),
    'rendre-privee': t('espace.action.rendre_privee'),
    desactiver: t('espace.action.desactiver'),
    reactiver: t('espace.action.reactiver'),
    pourvue: type === 'equipe' ? t('espace.action.complete') : t('espace.action.trouve'),
    rouvrir: t('espace.action.rouvrir'),
    supprimer: t('espace.action.supprimer'),
  }
  return libelles[action]
}

function libelleStatut(statut: string) {
  const libelles: Record<string, string> = {
    active: t('espace.statut.active'),
    desactivee: t('espace.statut.desactivee'),
    pourvue: t('espace.statut.pourvue'),
    expiree: t('espace.statut.expiree'),
    suspendue: t('espace.statut.suspendue'),
  }
  return libelles[statut] ?? statut
}

function confirmation(action: Action, ligne: Ligne) {
  if (action === 'supprimer') return t('espace.confirmer.supprimer')
  if (action === 'pourvue')
    return ligne.type === 'equipe' ? t('espace.confirmer.complete') : t('espace.confirmer.trouve')
  return t('espace.confirmer.rouvrir')
}

async function agir(action: Action, ligne: Ligne) {
  message.value = null
  if (action === 'rouvrir' && ligne.type === 'equipe') {
    rouvrirEquipe.value = ligne.annonce as AnnonceEquipe
    places.value = 1
    return
  }
  if (A_CONFIRMER.includes(action) && !window.confirm(confirmation(action, ligne))) return
  const id = ligne.annonce.id
  const prefixe = ligne.type === 'equipier' ? 'annonces-equipiers' : 'annonces-equipes'
  let reponse: { error?: unknown; response: Response }
  if (action === 'supprimer') {
    reponse =
      ligne.type === 'equipier'
        ? await api.DELETE('/api/v1/annonces-equipiers/{id}', { params: { path: { id } } })
        : await api.DELETE('/api/v1/annonces-equipes/{id}', { params: { path: { id } } })
  } else {
    // Chemins types par openapi-fetch ; la forme est la meme pour les deux types d'annonces.
    const chemin = `/api/v1/${prefixe}/{id}/${action}` as '/api/v1/annonces-equipiers/{id}/publier'
    reponse = await api.POST(chemin, { params: { path: { id } } })
  }
  terminer(reponse, action)
}

async function confirmerRouvrirEquipe() {
  if (!rouvrirEquipe.value) return
  const reponse = await api.POST('/api/v1/annonces-equipes/{id}/rouvrir', {
    params: { path: { id: rouvrirEquipe.value.id } },
    body: { places: places.value ?? 0 },
  })
  rouvrirEquipe.value = null
  terminer(reponse, 'rouvrir')
}

function terminer(reponse: { error?: unknown; response: Response }, action: Action) {
  if (reponse.response.ok) {
    message.value = {
      severite: 'success',
      texte: action === 'pourvue' ? t('espace.message.pourvue') : t('espace.message.fait'),
    }
  } else {
    const erreurs = erreursDeChamps(reponse.error)
    message.value = {
      severite: 'error',
      texte:
        erreurs.__all__ ??
        erreurs.places ??
        (reponse.error as { detail?: string })?.detail ??
        t('espace.message.erreur'),
    }
  }
  void charger()
}
</script>

<template>
  <section>
    <h1>{{ t('espace.annonces') }}</h1>
    <Message v-if="message" :severity="message.severite" data-test="message">{{
      message.texte
    }}</Message>
    <ProgressSpinner v-if="groupes === null" class="mnr-chargement" />
    <div v-else-if="groupes.length === 0" data-test="aucune-annonce">
      <p>{{ t('espace.aucune_annonce') }}</p>
      <p class="mnr-liens">
        <RouterLink to="/">{{ t('espace.voir_courses') }}</RouterLink>
        <RouterLink to="/moi/profil-equipier">{{ t('espace.creer_profil') }}</RouterLink>
      </p>
    </div>
    <section
      v-for="groupe in groupes"
      :key="groupe.course.uid"
      class="mnr-groupe"
      data-test="groupe-course"
    >
      <h2>
        <RouterLink v-if="groupe.course.visible" :to="`/courses/${groupe.course.uid}`">{{
          groupe.course.nom
        }}</RouterLink>
        <span v-else>{{ groupe.course.nom }}</span>
        <small> · {{ formaterDate(groupe.course.date_course, locale) }}</small>
      </h2>
      <article
        v-for="ligne in lignes(groupe)"
        :key="`${ligne.type}-${ligne.annonce.id}`"
        class="mnr-annonce"
        data-test="mon-annonce"
      >
        <div class="mnr-annonce-entete">
          <strong>{{ ligne.titre }}</strong>
          <Tag
            :value="libelleStatut(ligne.annonce.statut)"
            :severity="ligne.annonce.statut === 'active' ? 'success' : 'secondary'"
            data-test="statut"
          />
          <Tag
            :value="ligne.annonce.publique ? t('espace.publique') : t('espace.privee')"
            severity="info"
          />
          <Tag
            v-if="ligne.type === 'equipe' && (ligne.annonce as AnnonceEquipe).en_formation"
            :value="t('formation.badge')"
            severity="warn"
          />
          <span v-if="ligne.type === 'equipe'" class="mnr-doux">
            {{
              t(
                'liste.places',
                { n: (ligne.annonce as AnnonceEquipe).places },
                (ligne.annonce as AnnonceEquipe).places,
              )
            }}
          </span>
        </div>
        <p v-if="ligne.annonce.statut === 'suspendue'" class="mnr-doux">
          {{ t('espace.suspendue') }}
        </p>
        <div class="mnr-actions" data-test="actions">
          <template
            v-for="action in actionsDisponibles(
              ligne.annonce.statut,
              ligne.annonce.publique,
              groupe.course.periode === 'ouverte',
            )"
            :key="action"
          >
            <Button
              v-if="action === 'modifier'"
              as="router-link"
              :to="`/moi/annonces/${ligne.type}/${ligne.annonce.id}`"
              :label="libelleAction(action, ligne.type)"
              size="small"
              outlined
              :data-test="`action-${action}`"
            />
            <Button
              v-else
              :label="libelleAction(action, ligne.type)"
              size="small"
              :severity="action === 'supprimer' ? 'danger' : 'secondary'"
              :text="action === 'supprimer'"
              :data-test="`action-${action}`"
              @click="agir(action, ligne)"
            />
          </template>
          <RouterLink
            v-if="
              ligne.type === 'equipier' &&
              ligne.annonce.statut === 'active' &&
              groupe.course.periode === 'ouverte'
            "
            :to="`/moi/annonces/equipier/${ligne.annonce.id}/lancer-equipe`"
            data-test="lancer-equipe"
          >
            {{ t('formation.lien') }}
          </RouterLink>
          <RouterLink
            v-if="groupe.course.visible"
            :to="`/courses/${groupe.course.uid}/${ligne.type === 'equipier' ? 'equipiers' : 'equipes'}/${ligne.annonce.id}`"
          >
            {{ t('liste.voir_fiche') }}
          </RouterLink>
        </div>
      </article>
    </section>

    <Dialog
      :visible="rouvrirEquipe !== null"
      modal
      :header="t('espace.action.rouvrir')"
      @update:visible="rouvrirEquipe = null"
    >
      <div class="mnr-champ">
        <label for="rouvrir-places">{{ t('annonce.champ.places') }}</label>
        <InputNumber v-model="places" input-id="rouvrir-places" :min="1" :max="99" />
      </div>
      <template #footer>
        <Button
          :label="t('commun.annuler')"
          text
          severity="secondary"
          @click="rouvrirEquipe = null"
        />
        <Button
          :label="t('espace.action.rouvrir')"
          data-test="confirmer-rouvrir"
          @click="confirmerRouvrirEquipe"
        />
      </template>
    </Dialog>
  </section>
</template>

<style scoped>
.mnr-groupe h2 {
  font-size: 1.1rem;
  margin: 24px 0 8px;
}
.mnr-groupe h2 small {
  font-weight: 400;
  color: var(--mnr-texte-doux);
}
.mnr-annonce {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
  padding: 12px 14px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
}
.mnr-annonce-entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.mnr-annonce p {
  margin: 0;
}
.mnr-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}
.mnr-actions :deep(a.p-button) {
  text-decoration: none;
}
.mnr-doux {
  color: var(--mnr-texte-doux);
}
.mnr-liens {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
