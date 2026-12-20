<script setup lang="ts">
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { formaterDate } from '@/courses/format'
import PageIntrouvable from '@/views/PageIntrouvable.vue'

/**
 * Tableau de bord du proprietaire (fiche 8.1) : chiffres cles, tableau par categorie regroupe
 * par epreuve, courbe hebdomadaire (SVG, sans bibliotheque). Aussi pour une course terminee.
 */
type Statistiques = components['schemas']['StatistiquesOut']
type Serie = 'annonces_equipiers' | 'annonces_equipes' | 'conversations' | 'conclues'

const { t, locale } = useI18n()
const route = useRoute()
const uid = route.params.uid as string
const stats = ref<Statistiques | null>(null)
const etat = ref<'chargement' | 'ok' | 'introuvable' | 'interdit'>('chargement')

onMounted(async () => {
  const { data, response } = await api.GET('/api/v1/courses/{uid}/statistiques', {
    params: { path: { uid } },
  })
  if (data) {
    stats.value = data
    etat.value = 'ok'
  } else etat.value = response.status === 403 ? 'interdit' : 'introuvable'
})

const cartes = computed(() => {
  const s = stats.value!
  return [
    {
      cle: 'equipiers',
      valeur: s.annonces_equipiers.publiques + s.annonces_equipiers.privees,
      libelle: t('stats.annonces_equipiers'),
      detail: t('stats.publiques_privees', s.annonces_equipiers),
    },
    {
      cle: 'equipes',
      valeur: s.annonces_equipes,
      libelle: t('stats.annonces_equipes'),
      detail: s.equipes_en_formation
        ? t('stats.dont_formation', { n: s.equipes_en_formation })
        : '',
    },
    { cle: 'places', valeur: s.places_offertes, libelle: t('stats.places'), detail: '' },
    {
      cle: 'conversations',
      valeur: s.conversations_ouvertes,
      libelle: t('stats.conversations'),
      detail: t('stats.avec_reponse', { n: s.conversations_avec_reponse }),
    },
    {
      cle: 'conclues',
      valeur: s.conversations_conclues,
      libelle: t('stats.conclues'),
      detail: t('stats.refusees', { n: s.conversations_refusees }),
    },
  ]
})

const epreuves = computed(() => {
  const groupes = new Map<string, Statistiques['categories']>()
  for (const c of stats.value?.categories ?? []) {
    groupes.set(c.epreuve, [...(groupes.get(c.epreuve) ?? []), c])
  }
  return [...groupes.entries()].map(([nom, lignes]) => ({ nom, lignes }))
})

const statuts = ['active', 'desactivee', 'pourvue', 'expiree', 'suspendue'] as const
const libelleStatut = computed<Record<string, string>>(() => ({
  active: t('espace.statut.active'),
  desactivee: t('espace.statut.desactivee'),
  pourvue: t('espace.statut.pourvue'),
  expiree: t('espace.statut.expiree'),
  suspendue: t('espace.statut.suspendue'),
}))

// --- Courbe hebdomadaire ---
const LARGEUR = 600
const HAUTEUR = 180
const MARGE = 24
const series = computed<{ cle: Serie; libelle: string; couleur: string }[]>(() => [
  { cle: 'annonces_equipiers', libelle: t('stats.serie.equipiers'), couleur: '#002cbd' },
  { cle: 'annonces_equipes', libelle: t('stats.serie.equipes'), couleur: '#8d06c1' },
  { cle: 'conversations', libelle: t('stats.serie.conversations'), couleur: '#0f766e' },
  { cle: 'conclues', libelle: t('stats.serie.conclues'), couleur: '#f40754' },
])
const maximum = computed(() =>
  Math.max(1, ...(stats.value?.evolution ?? []).flatMap((s) => series.value.map((x) => s[x.cle]))),
)
function points(cle: Serie) {
  const semaines = stats.value?.evolution ?? []
  const pas = semaines.length > 1 ? (LARGEUR - 2 * MARGE) / (semaines.length - 1) : 0
  return semaines
    .map((s, i) => {
      const x = MARGE + i * pas
      const y = HAUTEUR - MARGE - (s[cle] / maximum.value) * (HAUTEUR - 2 * MARGE)
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}
</script>

<template>
  <PageIntrouvable v-if="etat === 'introuvable'" />
  <ProgressSpinner v-else-if="etat === 'chargement'" class="mnr-chargement" />
  <Message v-else-if="etat === 'interdit'" severity="error">{{ t('stats.interdit') }}</Message>
  <section v-else-if="stats" class="mnr-stats">
    <p>
      <RouterLink :to="`/mes-courses/${uid}`">{{
        t('commun.retour_vers', { page: t('gestion.mes_courses') })
      }}</RouterLink>
    </p>
    <h1>{{ t('stats.titre') }}</h1>
    <div class="mnr-cartes" data-test="chiffres">
      <div v-for="c in cartes" :key="c.cle" class="mnr-carte" :data-test="`chiffre-${c.cle}`">
        <strong>{{ c.valeur }}</strong>
        <span>{{ c.libelle }}</span>
        <small v-if="c.detail">{{ c.detail }}</small>
      </div>
    </div>

    <h2>{{ t('stats.par_categorie') }}</h2>
    <p class="mnr-doux">{{ t('stats.aide_categories') }}</p>
    <div v-for="e in epreuves" :key="e.nom" class="mnr-tableau">
      <h3 v-if="e.nom">{{ e.nom }}</h3>
      <table data-test="tableau-categories">
        <thead>
          <tr>
            <th scope="col">{{ t('stats.categorie') }}</th>
            <th scope="col">{{ t('stats.col_equipiers') }}</th>
            <th scope="col">{{ t('stats.col_equipes') }}</th>
            <th scope="col">{{ t('stats.col_places') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in e.lignes" :key="c.nom">
            <th scope="row">{{ c.nom }}</th>
            <td>{{ c.equipiers }}</td>
            <td>{{ c.equipes }}</td>
            <td>{{ c.places }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h2>{{ t('stats.par_statut') }}</h2>
    <table class="mnr-statuts" data-test="tableau-statuts">
      <thead>
        <tr>
          <th scope="col"></th>
          <th v-for="s in statuts" :key="s" scope="col">{{ libelleStatut[s] }}</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">{{ t('stats.col_equipiers') }}</th>
          <td v-for="s in statuts" :key="s">{{ stats.statuts_equipiers[s] ?? 0 }}</td>
        </tr>
        <tr>
          <th scope="row">{{ t('stats.col_equipes') }}</th>
          <td v-for="s in statuts" :key="s">{{ stats.statuts_equipes[s] ?? 0 }}</td>
        </tr>
      </tbody>
    </table>

    <h2>{{ t('stats.evolution') }}</h2>
    <p v-if="!stats.evolution.length" class="mnr-doux">{{ t('stats.aucune_donnee') }}</p>
    <figure v-else class="mnr-courbe" data-test="courbe">
      <svg :viewBox="`0 0 ${LARGEUR} ${HAUTEUR}`" role="img" :aria-label="t('stats.evolution')">
        <line
          :x1="MARGE"
          :y1="HAUTEUR - MARGE"
          :x2="LARGEUR - MARGE"
          :y2="HAUTEUR - MARGE"
          class="mnr-axe"
        />
        <polyline
          v-for="s in series"
          :key="s.cle"
          :points="points(s.cle)"
          :stroke="s.couleur"
          fill="none"
          stroke-width="2"
        />
      </svg>
      <figcaption>
        <span v-for="s in series" :key="s.cle" class="mnr-legende">
          <i :style="{ background: s.couleur }"></i>{{ s.libelle }}
        </span>
        <span class="mnr-doux">
          {{
            t('stats.periode', {
              debut: formaterDate(stats.evolution[0]!.semaine, locale),
              fin: formaterDate(stats.evolution[stats.evolution.length - 1]!.semaine, locale),
            })
          }}
        </span>
      </figcaption>
    </figure>

    <p>
      <a :href="`/api/v1/courses/${uid}/statistiques.csv`" data-test="csv">{{ t('stats.csv') }}</a>
    </p>
  </section>
</template>

<style scoped>
.mnr-cartes {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
}
.mnr-carte {
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.mnr-carte strong {
  font-size: 1.6rem;
}
.mnr-carte small {
  color: var(--mnr-texte-doux);
}
.mnr-tableau,
.mnr-statuts {
  overflow-x: auto;
}
table {
  border-collapse: collapse;
  width: 100%;
  margin-bottom: 12px;
}
th,
td {
  text-align: left;
  padding: 6px 8px;
  border-bottom: 1px solid var(--mnr-bordure);
}
td {
  text-align: right;
}
.mnr-statuts {
  display: block;
}
.mnr-courbe {
  margin: 0;
}
.mnr-courbe svg {
  width: 100%;
  height: auto;
}
.mnr-axe {
  stroke: var(--mnr-bordure);
}
.mnr-courbe figcaption {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 0.85rem;
}
.mnr-legende i {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 2px;
  margin-right: 4px;
}
.mnr-chargement {
  display: block;
  margin: 32px auto;
}
</style>
