// Verifie que chaque langue a exactement les cles de fr.json (fiche 8.2), avec les memes
// parametres {…} et le meme nombre de formes de pluriel. Lance par `npm run i18n:check` (CI).
import { readFileSync } from 'node:fs'

const LANGUES = ['en', 'de', 'it']
const lire = (langue) => JSON.parse(readFileSync(new URL(`../src/i18n/${langue}.json`, import.meta.url)))

function aplatir(objet, prefixe = '', resultat = {}) {
  for (const [cle, valeur] of Object.entries(objet)) {
    const chemin = prefixe ? `${prefixe}.${cle}` : cle
    if (valeur && typeof valeur === 'object') aplatir(valeur, chemin, resultat)
    else resultat[chemin] = String(valeur)
  }
  return resultat
}

const parametres = (texte) => [...texte.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(',')
const formes = (texte) => texte.split(' | ').length

const source = aplatir(lire('fr'))
let erreurs = 0
for (const langue of LANGUES) {
  const cible = aplatir(lire(langue))
  for (const cle of Object.keys(source)) {
    if (!(cle in cible)) {
      console.error(`${langue} : cle manquante ${cle}`)
      erreurs++
    } else if (parametres(source[cle]) !== parametres(cible[cle])) {
      console.error(`${langue} : parametres differents pour ${cle}`)
      erreurs++
    } else if (formes(source[cle]) !== formes(cible[cle])) {
      console.error(`${langue} : nombre de formes de pluriel different pour ${cle}`)
      erreurs++
    }
  }
  for (const cle of Object.keys(cible)) {
    if (!(cle in source)) {
      console.error(`${langue} : cle en trop ${cle}`)
      erreurs++
    }
  }
}
if (erreurs) {
  console.error(`${erreurs} probleme(s) de traduction`)
  process.exit(1)
}
console.log(`Traductions completes (${Object.keys(source).length} cles, ${LANGUES.join(', ')})`)
