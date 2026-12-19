import type { components } from '@/api/schema'

export type CourseCarte = components['schemas']['CourseCarteOut']
export type CoursePublic = components['schemas']['CoursePublicOut']
export type CourseTerminee = components['schemas']['CourseTermineeOut']
export type CategoriePublic = components['schemas']['CategoriePublicOut']
export type Periode = CourseCarte['periode']
export type CourseProprietaire = components['schemas']['CourseProprietaireOut']
export type Categorie = components['schemas']['CategorieOut']
export type CategorieIn = components['schemas']['CategorieIn']
export type CourseIn = components['schemas']['CourseIn']
export type EtatAffiche = CourseProprietaire['etat_affiche']
export type LienOrganisation = CourseIn['lien_organisation']
