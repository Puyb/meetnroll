import type { components } from '@/api/schema'

export type CourseCarte = components['schemas']['CourseCarteOut']
export type CoursePublic = components['schemas']['CoursePublicOut']
export type CourseTerminee = components['schemas']['CourseTermineeOut']
export type CategoriePublic = components['schemas']['CategoriePublicOut']
export type Periode = CourseCarte['periode']
