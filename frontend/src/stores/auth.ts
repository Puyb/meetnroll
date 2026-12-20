import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import { appelAllauth, type Flux, type ReponseAllauth } from '@/api/allauth'
import { langueCourante, surChangementLangue, type Langue } from '@/i18n'

export interface Moi {
  id: number
  email: string
  email_verifie: boolean
  langue: string
  est_admin: boolean
  /** Adresse suspendue apres des bounces (fiche 3.5). */
  email_suspendu?: boolean
  /** Nouvelle version des CGU a accepter (fiche 4.4). */
  cgu_a_accepter?: boolean
}

/**
 * Etat de session (allauth headless) : connexion uniquement par code e-mail, sans mot de passe.
 * Les « flows » en attente indiquent l'etape suivante (verify_email, login_by_code).
 */
export const useAuthStore = defineStore('auth', () => {
  const moi = ref<Moi | null>(null)
  const flux = ref<Flux[]>([])
  const charge = ref(false)

  const connecte = computed(() => moi.value !== null)
  const emailVerifie = computed(() => moi.value?.email_verifie ?? false)
  const enAttente = (id: string) => flux.value.some((f) => f.id === id && f.is_pending)
  const verificationEnAttente = computed(() => enAttente('verify_email'))
  const codeConnexionEnAttente = computed(() => enAttente('login_by_code'))

  async function chargerMoi() {
    const { data } = await api.GET('/api/v1/moi')
    moi.value = (data as Moi | undefined) ?? null
  }

  /** Met a jour l'etat a partir d'une reponse allauth (200 connecte, 401 flux en attente). */
  async function appliquer(reponse: ReponseAllauth): Promise<ReponseAllauth> {
    flux.value = reponse.data?.flows ?? []
    if (reponse.status === 200 && reponse.meta?.is_authenticated) {
      await chargerMoi()
      flux.value = []
    } else if (reponse.status === 401) {
      moi.value = null
    }
    return reponse
  }

  async function chargerSession() {
    try {
      await appliquer(await appelAllauth('GET', '/auth/session'))
    } finally {
      charge.value = true
    }
  }

  /** `suivant` : page demandee, reprise dans l'e-mail envoye si l'adresse a deja un compte. */
  const inscrire = async (
    email: string,
    majeur: boolean,
    turnstile = '',
    accepteCgu = false,
    suivant = '',
  ) =>
    appliquer(
      await appelAllauth('POST', '/auth/signup', {
        email,
        majeur,
        accepte_cgu: accepteCgu,
        langue: langueCourante(),
        turnstile,
        ...(suivant ? { suivant } : {}),
      }),
    )

  const verifierEmail = async (code: string) =>
    appliquer(await appelAllauth('POST', '/auth/email/verify', { key: code }))

  /** `suivant` : page demandee, reprise dans l'e-mail envoye si l'adresse n'a pas de compte. */
  const demanderCode = async (email: string, suivant = '') =>
    appliquer(
      await appelAllauth('POST', '/auth/code/request', { email, ...(suivant ? { suivant } : {}) }),
    )

  const confirmerCode = async (code: string) =>
    appliquer(await appelAllauth('POST', '/auth/code/confirm', { code }))

  const changerEmail = async (email: string) => appelAllauth('POST', '/account/email', { email })

  async function deconnecter() {
    await appliquer(await appelAllauth('DELETE', '/auth/session'))
    moi.value = null
  }

  async function enregistrerLangue(langue: Langue) {
    if (!moi.value) return
    const { data } = await api.PATCH('/api/v1/moi', { body: { langue } })
    if (data) moi.value = data as Moi
  }

  return {
    moi,
    flux,
    charge,
    connecte,
    emailVerifie,
    verificationEnAttente,
    codeConnexionEnAttente,
    chargerSession,
    chargerMoi,
    inscrire,
    verifierEmail,
    demanderCode,
    confirmerCode,
    changerEmail,
    deconnecter,
    enregistrerLangue,
  }
})

/** La langue choisie dans l'interface devient la langue des e-mails du compte connecte. */
export function brancherLangueCompte() {
  const store = useAuthStore()
  surChangementLangue((langue) => store.enregistrerLangue(langue))
}
