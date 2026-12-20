import { ref } from 'vue'
import { api } from '@/api/client'
import type { CoursePublic } from '@/courses/types'

/** Course de la page de publication : visible, et inscriptions ouvertes pour publier. */
export function useCoursePublication() {
  const course = ref<CoursePublic | null>(null)
  const etat = ref<'chargement' | 'ok' | 'introuvable' | 'close'>('chargement')

  async function chargerCourse(uid: string) {
    etat.value = 'chargement'
    const { data } = await api.GET('/api/v1/courses/{uid}', { params: { path: { uid } } })
    if (!data) etat.value = 'introuvable'
    else {
      course.value = data
      etat.value = data.periode === 'ouverte' ? 'ok' : 'close'
    }
  }
  return { course, etat, chargerCourse }
}

/** Code metier d'une reponse 409 ({detail, code, id?}). */
export function conflit(erreur: unknown): { code?: string; id?: number } {
  return (erreur as { code?: string; id?: number } | null) ?? {}
}
