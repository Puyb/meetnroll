import MarkdownIt from 'markdown-it'

/**
 * Pages legales (fiche 4.4) : Markdown sans HTML brut, inclus dans la compilation. Chaque fichier
 * commence par un en-tete `version` / `mise_a_jour`.
 */
const fichiers = import.meta.glob('./*/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>
const md = new MarkdownIt({ html: false, linkify: true })

export type PageLegale = 'mentions-legales' | 'confidentialite' | 'cgu'

export interface Rendu {
  html: string
  version: string
  miseAJour: string
}

export function rendre(page: PageLegale, langue: string): Rendu {
  // Pages legales non traduites en DE et IT (relecture juridique a prevoir) : version anglaise
  const source =
    fichiers[`./${langue}/${page}.md`] ??
    fichiers[`./en/${page}.md`] ??
    fichiers[`./fr/${page}.md`] ??
    ''
  const entete = /^---\n([\s\S]*?)\n---\n/.exec(source)
  const meta: Record<string, string> = {}
  for (const ligne of (entete?.[1] ?? '').split('\n')) {
    const [cle, ...valeur] = ligne.split(':')
    if (cle) meta[cle.trim()] = valeur.join(':').trim()
  }
  return {
    html: md.render(entete ? source.slice(entete[0].length) : source),
    version: meta.version ?? '',
    miseAJour: meta.mise_a_jour ?? '',
  }
}
