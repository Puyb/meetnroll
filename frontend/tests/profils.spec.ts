import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import FormProfilEquipier from '@/components/profils/FormProfilEquipier.vue'
import { appliquerLangue, i18n } from '@/i18n'
import { equipierVide } from '@/profils/types'
import { monterApp, simulerFetch } from './aides'

export const REFERENTIELS = {
  langues: ['fr', 'en', 'de', 'it', 'nl', 'es', 'pt', 'pl'],
  langues_frequentes: 7,
  sexes: [
    { valeur: 'H', libelle: 'Homme' },
    { valeur: 'F', libelle: 'Femme' },
  ],
  pratiques: [
    { valeur: 'endurance', libelle: 'Endurance' },
    { valeur: 'vitesse', libelle: 'Vitesse' },
  ],
  niveaux: [{ valeur: 'confirme', libelle: 'Confirmé' }],
  patins: [{ valeur: 'quad', libelle: 'Quad' }],
  experiences: [{ valeur: 'aucune', libelle: 'Aucune' }],
  objectifs: [{ valeur: 'fun', libelle: 'Le fun' }],
  participations: [{ valeur: 'aucune', libelle: 'Aucune' }],
  sexes_recherches: [{ valeur: 'indifferent', libelle: 'Indifférent' }],
}

function monterFormulaire(props: Record<string, unknown> = {}) {
  setActivePinia(createPinia())
  const valeur = ref(equipierVide())
  const wrapper = mount(FormProfilEquipier, {
    props: {
      modelValue: valeur.value,
      'onUpdate:modelValue': (v: typeof valeur.value) => (valeur.value = v),
      erreurs: {},
      ...props,
    },
    global: { plugins: [i18n, PrimeVue] },
  })
  return { wrapper, valeur }
}

describe('FormProfilEquipier', () => {
  beforeEach(() => {
    appliquerLangue('fr')
    simulerFetch({ 'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }] })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('affiche les champs obligatoires sans localisation', async () => {
    const { wrapper } = monterFormulaire()
    await flushPromises()
    const texte = wrapper.text()
    for (const libelle of [
      'Pseudo',
      'Date de naissance',
      'Sexe (au sens du règlement sportif)',
      'Langues parlées',
      'Pratiques',
      'Niveau',
      'Patins',
    ]) {
      expect(texte).toContain(libelle)
    }
    expect(texte).toContain("Votre âge n'est jamais affiché")
    expect(wrapper.find('#eq-pays').exists()).toBe(false)
    expect(texte).not.toMatch(/Ville|Code postal|Pays/)
    expect(wrapper.findAll('input[type="checkbox"]')).toHaveLength(2)
  })

  it('affiche les erreurs du serveur sous les champs', async () => {
    const { wrapper } = monterFormulaire({
      erreurs: { date_naissance: 'Meet and Roll est réservé aux personnes majeures.' },
    })
    await flushPromises()
    expect(wrapper.find('[data-test="erreur-date_naissance"]').text()).toBe(
      'Meet and Roll est réservé aux personnes majeures.',
    )
  })

  it('mode integre : sans formulaire ni bouton propres', async () => {
    const { wrapper } = monterFormulaire({ integre: true })
    await flushPromises()
    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.find('[data-test="envoyer-profil"]').exists()).toBe(false)
  })

  it('met a jour le modele', async () => {
    const { wrapper, valeur } = monterFormulaire()
    await flushPromises()
    await wrapper.find('[data-test="pseudo"]').setValue('Alice')
    expect(valeur.value.pseudo).toBe('Alice')
  })
})

describe('écran du profil d’équipier', () => {
  beforeEach(() => appliquerLangue('fr'))
  afterEach(() => vi.unstubAllGlobals())

  it('cree le profil et affiche les erreurs 422', async () => {
    const appels = simulerFetch({
      'GET /api/v1/referentiels': [{ status: 200, body: REFERENTIELS }],
      'GET /api/v1/moi/profil-equipier': [{ status: 404, body: { detail: 'Not Found' } }],
      'POST /api/v1/moi/profil-equipier': [
        {
          status: 422,
          body: { detail: [{ loc: ['body', 'pseudo'], msg: 'Au moins 2 caractères.', type: 'x' }] },
        },
      ],
    })
    const { wrapper } = await monterApp('/moi/profil-equipier')
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe("Créer mon profil d'équipier")
    await wrapper.find('[data-test="pseudo"]').setValue('A')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(appels.find((a) => a.cle === 'POST /api/v1/moi/profil-equipier')!.corps).toMatchObject({
      pseudo: 'A',
      experience_endurance: '',
    })
    expect(wrapper.text()).toContain('Au moins 2 caractères.')
  })
})
