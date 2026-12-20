import type { components } from '@/api/schema'
import type { Traduire } from '@/courses/format'

export type Eligibilite = components['schemas']['EligibiliteCategorieOut']
export type Raison = components['schemas']['RaisonOut']
export type AnnonceEquipierProprietaire = components['schemas']['AnnonceEquipierProprietaire']
export type AnnonceEquipeProprietaire = components['schemas']['AnnonceEquipeProprietaire']
export type Preremplissage = components['schemas']['PreremplissageOut']
export type TypeAnnonce = 'equipier' | 'equipe'

export interface FormulaireAnnonce {
  categories: number[]
  objectif: string
  participations_course: string
  meilleur_temps: string
  message: string
  publique: boolean
  places: number | null
  sexe_recherche: string
  composition_h: number | null
  composition_f: number | null
  en_formation: boolean
}

export function annonceVide(): FormulaireAnnonce {
  return {
    categories: [],
    objectif: '',
    participations_course: '',
    meilleur_temps: '',
    message: '',
    publique: true, // case « Publier » cochee par defaut (fiche 2.4)
    places: null,
    sexe_recherche: 'indifferent',
    composition_h: null,
    composition_f: null,
    en_formation: false,
  }
}

/** Applique un preremplissage : seules les valeurs fournies remplacent celles du formulaire. */
export function appliquerPreremplissage(
  f: FormulaireAnnonce,
  p: Preremplissage,
): FormulaireAnnonce {
  return {
    ...f,
    categories: p.categories ?? f.categories,
    objectif: p.objectif ?? f.objectif,
    participations_course: p.participations_course ?? f.participations_course,
    meilleur_temps: p.meilleur_temps ?? f.meilleur_temps,
    message: p.message ?? f.message,
    places: p.places ?? f.places,
    sexe_recherche: p.sexe_recherche ?? f.sexe_recherche,
    composition_h: p.composition_h ?? f.composition_h,
    composition_f: p.composition_f ?? f.composition_f,
  }
}

export function annonceDepuis(
  a: AnnonceEquipierProprietaire | AnnonceEquipeProprietaire,
): FormulaireAnnonce {
  return {
    categories: a.categories.map((c) => c.id),
    objectif: a.objectif,
    participations_course: a.participations_course,
    meilleur_temps: a.meilleur_temps,
    message: a.message,
    publique: a.publique,
    places: 'places' in a ? a.places : null,
    sexe_recherche: 'sexe_recherche' in a ? a.sexe_recherche : 'indifferent',
    composition_h: 'composition_h' in a ? (a.composition_h ?? null) : null,
    composition_f: 'composition_f' in a ? (a.composition_f ?? null) : null,
    en_formation: 'en_formation' in a ? a.en_formation : false,
  }
}

/** Corps commun ; places, sexe recherche, composition et formation : equipe seulement. */
export function corpsAnnonce(f: FormulaireAnnonce, type: TypeAnnonce) {
  const commun = {
    categories: f.categories,
    objectif: f.objectif,
    participations_course: f.participations_course ?? '',
    meilleur_temps: f.meilleur_temps,
    message: f.message,
    publique: f.publique,
  }
  return type === 'equipe'
    ? {
        ...commun,
        places: f.places,
        sexe_recherche: f.sexe_recherche,
        composition_h: f.composition_h,
        composition_f: f.composition_f,
        en_formation: f.en_formation,
      }
    : commun
}

/** Raison d'ineligibilite lisible : seuil de la categorie, jamais l'age de la personne. */
export function libelleRaison(r: Raison, t: Traduire): string {
  switch (r.code) {
    case 'age_min':
      return t('annonce.raison.age_min', { n: r.valeur })
    case 'age_max':
      return t('annonce.raison.age_max', { n: r.valeur })
    case 'sexe':
      return r.valeur === 'F' ? t('annonce.raison.femmes') : t('annonce.raison.hommes')
    default:
      return r.valeur === 'quad' ? t('annonce.raison.quad') : t('annonce.raison.en_ligne')
  }
}
