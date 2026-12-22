import { createRouter, createWebHistory, type Router, type RouteRecordRaw } from 'vue-router'
import { i18n } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    /** Cle i18n du titre de la page (document.title). */
    titre?: string
    /** Reserve aux membres connectes (redirection vers /inscription?next=..., qui permet
     * aussi de se connecter). */
    requiresAuth?: boolean
    /** Reserve aux comptes dont l'e-mail est verifie. */
    requiresVerifiedEmail?: boolean
    /** Listes d'une course (fiche 2.5). */
    typeListe?: 'equipes' | 'equipiers'
    /** Fiche d'annonce (fiche 2.6). */
    typeFiche?: 'equipier' | 'equipe'
    /** Candidature (fiche 2.9), reservee aux membres connectes (Q33). */
    typeCandidature?: 'annonce_equipe' | 'annonce_equipier'
    /** Pages legales (fiche 4.4). */
    pageLegale?: 'mentions-legales' | 'confidentialite' | 'cgu'
  }
}

// Routes en francais, sans prefixe de langue. Chaque tache ajoute les siennes.
export const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'accueil',
    component: () => import('@/views/AccueilVue.vue'),
  },
  {
    path: '/inscription',
    name: 'inscription',
    component: () => import('@/views/comptes/AccesCompteVue.vue'),
    meta: { titre: 'acces.titre' },
  },
  {
    path: '/connexion',
    name: 'connexion',
    component: () => import('@/views/comptes/AccesCompteVue.vue'),
    meta: { titre: 'acces.titre' },
  },
  {
    path: '/connexion/code',
    name: 'connexion-code',
    component: () => import('@/views/comptes/ConnexionCodeVue.vue'),
    meta: { titre: 'connexion.titre' },
  },
  {
    path: '/compte/verification/:key?',
    name: 'verification',
    component: () => import('@/views/comptes/VerificationVue.vue'),
    meta: { titre: 'verification.titre' },
  },
  {
    path: '/compte',
    name: 'compte',
    component: () => import('@/views/comptes/CompteVue.vue'),
    meta: { titre: 'compte.titre', requiresAuth: true },
  },
  { path: '/messages', redirect: '/moi/messages' },
  {
    // « Mon espace » (fiche 2.7) : navigation commune autour des pages du membre.
    path: '/moi',
    component: () => import('@/views/espace/EspaceLayout.vue'),
    meta: { requiresVerifiedEmail: true },
    children: [
      { path: '', redirect: '/moi/annonces' },
      {
        path: 'annonces',
        name: 'mes-annonces',
        component: () => import('@/views/espace/MesAnnoncesVue.vue'),
        meta: { titre: 'espace.annonces' },
      },
      {
        path: 'annonces/equipier/:id(\\d+)/lancer-equipe',
        name: 'lancer-equipe',
        component: () => import('@/views/annonces/LancerEquipeVue.vue'),
        meta: { titre: 'formation.titre' },
      },
      {
        path: 'annonces/:type(equipier|equipe)/:id(\\d+)',
        name: 'modifier-annonce',
        component: () => import('@/views/annonces/ModifierAnnonceVue.vue'),
        meta: { titre: 'annonce.modifier' },
      },
      {
        path: 'suggestions',
        name: 'suggestions',
        component: () => import('@/views/espace/SuggestionsVue.vue'),
        meta: { titre: 'suggestions.titre' },
      },
      {
        path: 'messages',
        name: 'messages',
        component: () => import('@/views/messagerie/MessagesVue.vue'),
        meta: { titre: 'messagerie.titre' },
      },
      {
        path: 'messages/:id(\\d+)',
        name: 'conversation',
        component: () => import('@/views/messagerie/FilVue.vue'),
        meta: { titre: 'messagerie.titre' },
      },
      {
        path: 'profil-equipier',
        name: 'profil-equipier',
        component: () => import('@/views/profils/ProfilEquipierVue.vue'),
        meta: { titre: 'profil.mon_profil' },
      },
      {
        path: 'equipes',
        name: 'mes-equipes',
        component: () => import('@/views/profils/MesEquipesVue.vue'),
        meta: { titre: 'profil.mes_equipes' },
      },
      {
        path: 'equipes/nouvelle',
        name: 'nouvelle-equipe',
        component: () => import('@/views/profils/EquipeVue.vue'),
        meta: { titre: 'profil.nouvelle_equipe' },
      },
      {
        path: 'equipes/:id(\\d+)',
        name: 'equipe',
        component: () => import('@/views/profils/EquipeVue.vue'),
        meta: { titre: 'profil.mes_equipes' },
      },
      // Chemins absolus : « Mes courses » (fiche 1.3) garde son adresse, dans la navigation.
      {
        path: '/mes-courses',
        name: 'mes-courses',
        component: () => import('@/views/courses/MesCoursesVue.vue'),
        meta: { titre: 'gestion.mes_courses' },
      },
      {
        path: '/mes-courses/nouvelle',
        name: 'nouvelle-course',
        component: () => import('@/views/courses/NouvelleCourseVue.vue'),
        meta: { titre: 'gestion.creer' },
      },
      {
        path: '/mes-courses/:uid',
        name: 'gestion-course',
        component: () => import('@/views/courses/GestionCourseVue.vue'),
        meta: { titre: 'gestion.mes_courses' },
      },
      {
        path: '/mes-courses/:uid/moderation',
        name: 'moderation-course',
        component: () => import('@/views/courses/ModerationCourseVue.vue'),
        meta: { titre: 'moderation_course.titre' },
      },
      {
        path: '/mes-courses/:uid/statistiques',
        name: 'statistiques-course',
        component: () => import('@/views/courses/StatistiquesVue.vue'),
        meta: { titre: 'stats.titre' },
      },
      {
        path: '/mes-courses/:uid/categories',
        name: 'categories-course',
        component: () => import('@/views/courses/CategoriesVue.vue'),
        meta: { titre: 'categories.titre' },
      },
    ],
  },
  {
    path: '/courses/:uid',
    name: 'course',
    component: () => import('@/views/courses/CourseVue.vue'),
  },
  {
    path: '/courses/:uid/publier/equipier',
    name: 'publier-equipier',
    component: () => import('@/views/annonces/PublierEquipierVue.vue'),
    meta: { titre: 'annonce.publier_equipier', requiresVerifiedEmail: true },
  },
  {
    path: '/courses/:uid/publier/equipe',
    name: 'publier-equipe',
    component: () => import('@/views/annonces/PublierEquipeVue.vue'),
    meta: { titre: 'annonce.publier_equipe', requiresVerifiedEmail: true },
  },
  {
    path: '/courses/:uid/equipes',
    name: 'liste-equipes',
    component: () => import('@/views/annonces/ListeAnnoncesVue.vue'),
    meta: { titre: 'liste.onglet_equipes', typeListe: 'equipes' },
  },
  {
    path: '/courses/:uid/equipiers',
    name: 'liste-equipiers',
    component: () => import('@/views/annonces/ListeAnnoncesVue.vue'),
    meta: { titre: 'liste.onglet_equipiers', typeListe: 'equipiers' },
  },
  {
    path: '/courses/:uid/equipiers/:id(\\d+)',
    name: 'fiche-equipier',
    component: () => import('@/views/annonces/FicheAnnonceVue.vue'),
    meta: { typeFiche: 'equipier' },
  },
  {
    path: '/courses/:uid/equipes/:id(\\d+)',
    name: 'fiche-equipe',
    component: () => import('@/views/annonces/FicheAnnonceVue.vue'),
    meta: { typeFiche: 'equipe' },
  },
  {
    path: '/courses/:uid/equipes/:id(\\d+)/candidater',
    name: 'candidater',
    component: () => import('@/views/annonces/CandidatureVue.vue'),
    // Q33 : un visiteur sans compte passe d'abord par /inscription, puis revient ici.
    meta: {
      titre: 'liste.candidater',
      typeCandidature: 'annonce_equipe',
      requiresVerifiedEmail: true,
    },
  },
  {
    path: '/courses/:uid/equipiers/:id(\\d+)/contacter',
    name: 'contacter',
    component: () => import('@/views/annonces/CandidatureVue.vue'),
    meta: {
      titre: 'liste.contacter',
      typeCandidature: 'annonce_equipier',
      requiresVerifiedEmail: true,
    },
  },
  ...(['mentions-legales', 'confidentialite', 'cgu'] as const).map((page) => ({
    path: `/${page}`,
    name: page,
    component: () => import('@/views/PageLegaleVue.vue'),
    meta: {
      pageLegale: page,
      titre: {
        'mentions-legales': 'pied.mentions_legales',
        confidentialite: 'pied.confidentialite',
        cgu: 'pied.cgu',
      }[page],
    },
  })),
  {
    // Adresse courte sans edition visible (fiche 8.3)
    path: '/edition-a-venir/:slug',
    name: 'edition-a-venir',
    component: () => import('@/views/courses/EditionAVenirVue.vue'),
    meta: { titre: 'alias.a_venir_titre' },
  },
  {
    // Lien d'enduroller apres l'inscription d'une equipe (fiche 7.3)
    path: '/integration/enduroller/equipe',
    name: 'prefill-equipe',
    component: () => import('@/views/integration/PrefillEquipeVue.vue'),
    meta: { titre: 'prefill.titre' },
  },
  {
    // Lien « Ne plus recevoir ces e-mails » d'un digest (fiche 5.5), sans connexion.
    path: '/desinscription/:jeton',
    name: 'desinscription',
    component: () => import('@/views/comptes/DesinscriptionVue.vue'),
    meta: { titre: 'desinscription.titre' },
  },
  {
    // Lien d'un e-mail de rappel (fiche 2.8) : utilisable sans etre connecte.
    path: '/annonces/actualite/:jeton',
    name: 'actualite',
    component: () => import('@/views/annonces/ActualiteVue.vue'),
    meta: { titre: 'actualite.titre' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'introuvable',
    component: () => import('@/views/PageIntrouvable.vue'),
    meta: { titre: 'introuvable.titre' },
  },
]

/** Gardes « connecte » et « e-mail verifie ». */
export function installerGardes(routeur: Router): void {
  routeur.beforeEach(async (to) => {
    const auth = useAuthStore()
    if (!auth.charge) await auth.chargerSession()
    if ((to.meta.requiresAuth || to.meta.requiresVerifiedEmail) && !auth.connecte) {
      // La plupart des visiteurs arretes ici (« Publier mon annonce »…) n'ont pas encore de
      // compte : la page montre la creation de compte en premier, et la connexion a cote.
      return { path: '/inscription', query: { next: to.fullPath } }
    }
    if (to.meta.requiresVerifiedEmail && !auth.emailVerifie) {
      return { path: '/compte/verification', query: { next: to.fullPath } }
    }
    return true
  })
}

export function creerRouteur() {
  const routeur = createRouter({ history: createWebHistory(), routes })
  installerGardes(routeur)
  routeur.afterEach((to) => {
    const titre = to.meta.titre ? i18n.global.t(to.meta.titre) : null
    document.title = titre ? `${titre} · Meet and Roll` : 'Meet and Roll'
  })
  return routeur
}
