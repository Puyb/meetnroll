import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { i18n } from '@/i18n'

declare module 'vue-router' {
  interface RouteMeta {
    /** Cle i18n du titre de la page (document.title). */
    titre?: string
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
    path: '/:pathMatch(.*)*',
    name: 'introuvable',
    component: () => import('@/views/PageIntrouvable.vue'),
    meta: { titre: 'introuvable.titre' },
  },
]

export function creerRouteur() {
  const routeur = createRouter({ history: createWebHistory(), routes })
  routeur.afterEach((to) => {
    const titre = to.meta.titre ? i18n.global.t(to.meta.titre) : null
    document.title = titre ? `${titre} · Meet and Roll` : 'Meet and Roll'
  })
  return routeur
}
