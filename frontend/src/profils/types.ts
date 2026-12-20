import type { components } from '@/api/schema'

export type ProfilEquipierIn = components['schemas']['ProfilEquipierIn']
export type ProfilEquipeIn = components['schemas']['ProfilEquipeIn']
export type EquipierProprietaire = components['schemas']['EquipierProprietaire']
export type EquipeProprietaire = components['schemas']['EquipeProprietaire']
export type Referentiels = components['schemas']['ReferentielsOut']
export type Choix = components['schemas']['ChoixOut']

/** Formulaire d'equipier : les listes a choix unique peuvent etre vides avant saisie. */
export type FormulaireEquipier = Omit<ProfilEquipierIn, 'sexe' | 'niveau' | 'patins'> & {
  sexe: ProfilEquipierIn['sexe'] | ''
  niveau: ProfilEquipierIn['niveau'] | ''
  patins: ProfilEquipierIn['patins'] | ''
}
export type FormulaireEquipe = Omit<ProfilEquipeIn, 'niveau'> & {
  niveau: ProfilEquipeIn['niveau'] | ''
}

export function equipierVide(): FormulaireEquipier {
  return {
    pseudo: '',
    date_naissance: '',
    sexe: '',
    langues: [],
    pratiques: [],
    niveau: '',
    patins: '',
    club: '',
    experience_endurance: '',
    courses_passees: '',
    presentation: '',
  }
}

export function equipierDepuis(p: EquipierProprietaire): FormulaireEquipier {
  return {
    pseudo: p.pseudo,
    date_naissance: p.date_naissance,
    sexe: p.sexe as FormulaireEquipier['sexe'],
    langues: [...p.langues],
    pratiques: [...p.pratiques] as FormulaireEquipier['pratiques'],
    niveau: p.niveau as FormulaireEquipier['niveau'],
    patins: p.patins as FormulaireEquipier['patins'],
    club: p.club,
    experience_endurance: p.experience_endurance as FormulaireEquipier['experience_endurance'],
    courses_passees: p.courses_passees,
    presentation: p.presentation,
  }
}

export function equipeVide(): FormulaireEquipe {
  return {
    nom: '',
    nom_capitaine_public: '',
    pays: 'FR',
    ville: '',
    region: '',
    langues_acceptees: [],
    site_web: '',
    pratiques: [],
    niveau: '',
    experience_endurance: '',
    courses_passees: '',
    presentation: '',
  }
}

export function equipeDepuis(e: EquipeProprietaire): FormulaireEquipe {
  return {
    nom: e.nom,
    nom_capitaine_public: e.nom_capitaine_public,
    pays: e.pays,
    ville: e.ville,
    region: e.region,
    langues_acceptees: [...e.langues_acceptees],
    site_web: e.site_web,
    pratiques: [...e.pratiques] as FormulaireEquipe['pratiques'],
    niveau: e.niveau as FormulaireEquipe['niveau'],
    experience_endurance: e.experience_endurance as FormulaireEquipe['experience_endurance'],
    courses_passees: e.courses_passees,
    presentation: e.presentation,
  }
}

/** Corps envoye a l'API : un choix efface (null) redevient '' ; les champs requis sont
 * verifies par le serveur (422 par champ). */
export function corpsEquipier(f: FormulaireEquipier): ProfilEquipierIn {
  return {
    ...f,
    date_naissance: f.date_naissance || null,
    experience_endurance: f.experience_endurance ?? '',
  }
}

export function corpsEquipe(f: FormulaireEquipe): ProfilEquipeIn {
  return { ...f, experience_endurance: f.experience_endurance ?? '' }
}
