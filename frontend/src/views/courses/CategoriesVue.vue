<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api, erreursDeChamps } from '@/api/client'
import DialogueCategorie from '@/components/courses/DialogueCategorie.vue'
import { conditionsCategorie } from '@/courses/format'
import type { Categorie, CategorieIn, CourseProprietaire } from '@/courses/types'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

const { t } = useI18n()
const route = useRoute()

const course = ref<CourseProprietaire | null>(null)
const categories = ref<Categorie[]>([])
const introuvable = ref(false)
const erreurOrdre = ref(false)

const dialogue = ref(false)
const enCours = ref<Categorie | null>(null)
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)

function trier(liste: Categorie[]) {
  return [...liste].sort((a, b) => a.ordre - b.ordre || a.nom.localeCompare(b.nom))
}

async function charger(uid: string) {
  const { data, response } = await api.GET('/api/v1/courses/{uid}/gestion', {
    params: { path: { uid } },
  })
  if (data) {
    course.value = data
    categories.value = trier(data.categories)
  } else if (response.status === 404) {
    introuvable.value = true
  }
}
watch(
  () => route.params.uid as string,
  (uid) => uid && charger(uid),
  { immediate: true },
)

/** Groupes par epreuve, dans l'ordre de leur premiere categorie (comme la page publique). */
const groupes = computed(() => {
  const resultat = new Map<string, Categorie[]>()
  for (const categorie of categories.value) {
    if (!resultat.has(categorie.epreuve)) resultat.set(categorie.epreuve, [])
    resultat.get(categorie.epreuve)!.push(categorie)
  }
  return [...resultat.entries()].map(([nom, liste]) => ({ nom, liste }))
})
const epreuves = computed(() => groupes.value.map((g) => g.nom).filter(Boolean))

// --- Ordre : glisser-deposer (souris) ou fleches (telephone, clavier) ---

async function enregistrerOrdre(nouvelles: Categorie[]) {
  if (!course.value) return
  categories.value = nouvelles.map((c, ordre) => ({ ...c, ordre }))
  erreurOrdre.value = false
  const { data } = await api.POST('/api/v1/courses/{uid}/categories/ordre', {
    params: { path: { uid: course.value.uid } },
    body: { ids: nouvelles.map((c) => c.id) },
  })
  if (data) categories.value = trier(data)
  else {
    erreurOrdre.value = true
    await charger(course.value.uid)
  }
}

function deplacer(epreuve: string, depuis: number, vers: number) {
  const nouvelles = groupes.value.flatMap((groupe) => {
    if (groupe.nom !== epreuve) return groupe.liste
    const liste = [...groupe.liste]
    if (vers < 0 || vers >= liste.length) return liste
    const [deplacee] = liste.splice(depuis, 1)
    liste.splice(vers, 0, deplacee!)
    return liste
  })
  void enregistrerOrdre(nouvelles)
}

const glissee = ref<{ epreuve: string; index: number } | null>(null)
function deposer(epreuve: string, index: number) {
  if (glissee.value && glissee.value.epreuve === epreuve && glissee.value.index !== index) {
    deplacer(epreuve, glissee.value.index, index)
  }
  glissee.value = null
}

// --- Ajout, modification, suppression ---

function ouvrir(categorie: Categorie | null) {
  enCours.value = categorie
  erreurs.value = {}
  dialogue.value = true
}

async function enregistrer(valeurs: CategorieIn) {
  if (!course.value) return
  erreurs.value = {}
  envoi.value = true
  try {
    const { data, error } = enCours.value
      ? await api.PATCH('/api/v1/categories/{id}', {
          params: { path: { id: enCours.value.id } },
          body: valeurs,
        })
      : await api.POST('/api/v1/courses/{uid}/categories', {
          params: { path: { uid: course.value.uid } },
          body: valeurs,
        })
    if (data) {
      categories.value = trier([...categories.value.filter((c) => c.id !== data.id), data])
      dialogue.value = false
    } else {
      erreurs.value = erreursDeChamps(error)
    }
  } finally {
    envoi.value = false
  }
}

async function supprimer(categorie: Categorie) {
  if (!window.confirm(t('categories.confirmer_suppression', { nom: categorie.nom }))) return
  const { response } = await api.DELETE('/api/v1/categories/{id}', {
    params: { path: { id: categorie.id } },
  })
  if (response.ok) categories.value = categories.value.filter((c) => c.id !== categorie.id)
}
</script>

<template>
  <PageIntrouvable v-if="introuvable" />
  <ProgressSpinner v-else-if="!course" class="mnr-chargement" />
  <section v-else class="mnr-editeur">
    <p>
      <RouterLink :to="`/mes-courses/${course.uid}`">{{
        t('commun.retour_vers', { page: course.nom })
      }}</RouterLink>
    </p>
    <div class="mnr-titre">
      <h1>{{ t('categories.titre') }}</h1>
      <Button
        :label="t('categories.ajouter')"
        data-test="ajouter-categorie"
        @click="ouvrir(null)"
      />
    </div>
    <p class="mnr-aide">{{ t('categories.aide.generale') }}</p>
    <Message v-if="erreurOrdre" severity="error">{{ t('categories.erreur_ordre') }}</Message>
    <p v-if="categories.length === 0" data-test="aucune-categorie">{{ t('categories.aucune') }}</p>

    <section v-for="groupe in groupes" :key="groupe.nom" class="mnr-groupe" data-test="groupe">
      <h2>{{ groupe.nom || t('categories.sans_epreuve') }}</h2>
      <ul>
        <li
          v-for="(categorie, index) in groupe.liste"
          :key="categorie.id"
          draggable="true"
          data-test="categorie"
          :class="{ 'mnr-glissee': glissee?.epreuve === groupe.nom && glissee.index === index }"
          @dragstart="glissee = { epreuve: groupe.nom, index }"
          @dragover.prevent
          @drop.prevent="deposer(groupe.nom, index)"
          @dragend="glissee = null"
        >
          <span class="mnr-poignee" aria-hidden="true"></span>
          <div class="mnr-categorie">
            <strong>{{ categorie.nom }}</strong>
            <span class="mnr-code">{{ categorie.code }}</span>
            <p class="mnr-aide">{{ conditionsCategorie(categorie, t).join(' · ') }}</p>
            <Message
              v-if="categorie.aucun_membre_eligible"
              severity="warn"
              size="small"
              data-test="avertissement"
            >
              {{ t('categories.aucun_membre_eligible') }}
            </Message>
          </div>
          <div class="mnr-outils">
            <Button
              class="mnr-fleche mnr-fleche-haut"
              :aria-label="t('categories.monter')"
              :disabled="index === 0"
              text
              size="small"
              data-test="monter"
              @click="deplacer(groupe.nom, index, index - 1)"
            />
            <Button
              class="mnr-fleche mnr-fleche-bas"
              :aria-label="t('categories.descendre')"
              :disabled="index === groupe.liste.length - 1"
              text
              size="small"
              data-test="descendre"
              @click="deplacer(groupe.nom, index, index + 1)"
            />
            <Button
              :label="t('gestion.modifier')"
              text
              size="small"
              data-test="modifier"
              @click="ouvrir(categorie)"
            />
            <Button
              :label="t('categories.supprimer')"
              text
              size="small"
              severity="danger"
              data-test="supprimer"
              @click="supprimer(categorie)"
            />
          </div>
        </li>
      </ul>
    </section>

    <DialogueCategorie
      v-model:visible="dialogue"
      :categorie="enCours"
      :epreuves="epreuves"
      :codes-existants="categories.filter((c) => c.id !== enCours?.id).map((c) => c.code)"
      :erreurs="erreurs"
      :envoi="envoi"
      @enregistrer="enregistrer"
    />
  </section>
</template>

<style scoped>
.mnr-editeur {
  max-width: 760px;
}
.mnr-titre {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
  margin: 4px 0;
}
.mnr-groupe h2 {
  font-size: 1.1rem;
  margin: 24px 0 8px;
}
.mnr-groupe ul {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.mnr-groupe li {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 10px 12px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 10px;
  background: #fff;
  flex-wrap: wrap;
}
.mnr-glissee {
  opacity: 0.5;
}
.mnr-poignee {
  cursor: grab;
  align-self: center;
  width: 10px;
  height: 18px;
  background: radial-gradient(circle, var(--mnr-texte-doux) 1.5px, transparent 2px) 0 0 / 5px 6px;
}
.mnr-categorie {
  flex: 1 1 220px;
  min-width: 0;
}
.mnr-code {
  margin-left: 8px;
  color: var(--mnr-texte-doux);
  font-size: 0.85rem;
}
.mnr-outils {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
}
.mnr-fleche::before {
  font-size: 1.1rem;
  line-height: 1;
}
.mnr-fleche-haut::before {
  content: '↑';
}
.mnr-fleche-bas::before {
  content: '↓';
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
@media (hover: none) {
  .mnr-poignee {
    display: none;
  }
}
</style>
