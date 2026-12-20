import { api, erreursDeChamps } from '@/api/client'

type Resultat = { ok: true } | { ok: false; erreur: string }

function formulaire(champ: string, fichier: File) {
  const corps = new FormData()
  corps.append(champ, fichier)
  return corps
}

export async function envoyerPhoto(fichier: File): Promise<Resultat> {
  const { error, response } = await api.POST('/api/v1/moi/profil-equipier/photo', {
    body: formulaire('photo', fichier) as unknown as { photo: string },
  })
  return response.ok ? { ok: true } : { ok: false, erreur: erreursDeChamps(error).photo ?? '' }
}

export async function envoyerLogoEquipe(id: number, fichier: File): Promise<Resultat> {
  const { error, response } = await api.POST('/api/v1/moi/equipes/{id}/logo', {
    params: { path: { id } },
    body: formulaire('logo', fichier) as unknown as { logo: string },
  })
  return response.ok ? { ok: true } : { ok: false, erreur: erreursDeChamps(error).logo ?? '' }
}

export async function envoyerLogoCourse(uid: string, fichier: File): Promise<Resultat> {
  const { error, response } = await api.POST('/api/v1/courses/{uid}/logo', {
    params: { path: { uid } },
    body: formulaire('fichier', fichier) as unknown as { fichier: string },
  })
  return response.ok ? { ok: true } : { ok: false, erreur: erreursDeChamps(error).fichier ?? '' }
}
