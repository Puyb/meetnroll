<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { erreursAllauth } from '@/api/allauth'
import ChampCode from '@/components/comptes/ChampCode.vue'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import { allerVers, destinationSure } from '@/navigation'
import { useAuthStore } from '@/stores/auth'

/**
 * Creer un compte et se connecter sur une seule page (/inscription et /connexion).
 * La plupart des visiteurs renvoyes ici par un bouton (« Publier mon annonce »…) n'ont pas
 * de compte : les deux blocs sont cote a cote, celui de la route en premier. Le « next »
 * est conserve a chaque etape, jusqu'au retour sur la page demandee.
 */
const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const routeur = useRouter()

const inscriptionDabord = computed(() => route.name !== 'connexion')
const suivant = computed(() => destinationSure(route.query.next, ''))

// --- Creer un compte (email prerempli par une invitation, fiche 7.2)
const emailInscription = ref(typeof route.query.email === 'string' ? route.query.email : '')
const majeur = ref(false)
const accepteCgu = ref(false)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)
const erreursInscription = ref<Record<string, string>>({})
const envoiInscription = ref(false)

// --- Etape du code de verification, qui remplace les deux blocs
const etape = ref<'choix' | 'code'>('choix')
const code = ref('')
const erreurCode = ref('')
const envoiCode = ref(false)

// --- Se connecter
const emailConnexion = ref('')
const erreursConnexion = ref<Record<string, string>>({})
const envoiConnexion = ref(false)

onMounted(() => {
  // Page rechargee (ou retour depuis la messagerie du telephone) pendant la verification
  if (auth.verificationEnAttente) etape.value = 'code'
})

async function inscrire() {
  erreursInscription.value = {}
  if (!majeur.value) {
    erreursInscription.value = { majeur: t('inscription.majeur_requis') }
    return
  }
  envoiInscription.value = true
  try {
    const reponse = await auth.inscrire(
      emailInscription.value,
      majeur.value,
      turnstile.value,
      accepteCgu.value,
      suivant.value,
    )
    widget.value?.reinitialiser()
    if (reponse.status === 400) erreursInscription.value = erreursAllauth(reponse)
    else if (auth.verificationEnAttente) etape.value = 'code'
    else if (auth.connecte) await allerVers(routeur, route.query.next)
  } finally {
    envoiInscription.value = false
  }
}

async function verifier() {
  erreurCode.value = ''
  envoiCode.value = true
  try {
    const reponse = await auth.verifierEmail(code.value.trim())
    if (reponse.status === 200) await allerVers(routeur, route.query.next)
    else erreurCode.value = erreursAllauth(reponse).key ?? t('commun.code_invalide')
  } finally {
    envoiCode.value = false
  }
}

function recommencer() {
  code.value = ''
  erreurCode.value = ''
  etape.value = 'choix'
}

// /inscription et /connexion partagent ce composant : le lien « Se connecter » de l'etape du
// code change de route sans remonter la page
watch(() => route.name, recommencer)

async function demanderCode() {
  erreursConnexion.value = {}
  envoiConnexion.value = true
  try {
    const reponse = await auth.demanderCode(emailConnexion.value, suivant.value)
    if (reponse.status === 400) erreursConnexion.value = erreursAllauth(reponse)
    else await routeur.push({ path: '/connexion/code', query: { next: route.query.next } })
  } finally {
    envoiConnexion.value = false
  }
}
</script>

<template>
  <section v-if="etape === 'code'" class="mnr-formulaire-etroit">
    <h1>{{ t('inscription.titre') }}</h1>
    <form novalidate data-test="etape-code" @submit.prevent="verifier">
      <p>
        {{
          emailInscription
            ? t('inscription.code_envoye', { email: emailInscription })
            : t('inscription.code_envoye_sans_email')
        }}
      </p>
      <ChampCode v-model="code" :erreur="erreurCode" />
      <Button type="submit" :label="t('commun.valider')" :loading="envoiCode" />
      <p class="mnr-acces-aide" data-test="deja-un-compte">
        {{ t('acces.deja_un_compte') }}
        <RouterLink :to="{ path: '/connexion', query: { next: route.query.next } }">
          {{ t('acces.se_connecter') }}
        </RouterLink>
      </p>
      <p>
        <a href="#" data-test="recommencer" @click.prevent="recommencer">
          {{ t('acces.autre_adresse') }}
        </a>
      </p>
    </form>
  </section>

  <section v-else class="mnr-acces">
    <h1>{{ t('acces.titre') }}</h1>
    <p>{{ suivant ? t('acces.intro_suivant') : t('acces.intro') }}</p>
    <div class="mnr-acces-blocs" :class="{ 'mnr-acces-connexion-dabord': !inscriptionDabord }">
      <form
        class="mnr-acces-bloc"
        novalidate
        data-test="bloc-inscription"
        aria-labelledby="titre-inscription"
        @submit.prevent="inscrire"
      >
        <h2 id="titre-inscription">{{ t('acces.nouveau') }}</h2>
        <p>{{ t('inscription.intro') }}</p>
        <div class="mnr-champ">
          <label for="email-inscription">{{ t('commun.email') }}</label>
          <InputText
            id="email-inscription"
            v-model="emailInscription"
            type="email"
            autocomplete="email"
            data-test="email-inscription"
            :invalid="!!erreursInscription.email"
          />
          <small v-if="erreursInscription.email" class="mnr-erreur">
            {{ erreursInscription.email }}
          </small>
        </div>
        <div class="mnr-champ mnr-case">
          <Checkbox v-model="majeur" input-id="majeur" binary data-test="majeur" />
          <label for="majeur">{{ t('inscription.majeur') }}</label>
        </div>
        <small v-if="erreursInscription.majeur" class="mnr-erreur" data-test="erreur-majeur">
          {{ erreursInscription.majeur }}
        </small>
        <div class="mnr-champ mnr-case">
          <Checkbox v-model="accepteCgu" input-id="accepte_cgu" binary data-test="accepte-cgu" />
          <label for="accepte_cgu">
            <i18n-t keypath="legal.j_accepte" tag="span">
              <template #cgu
                ><RouterLink to="/cgu" target="_blank">{{ t('pied.cgu') }}</RouterLink></template
              >
              <template #confidentialite>
                <RouterLink to="/confidentialite" target="_blank">{{
                  t('legal.politique')
                }}</RouterLink>
              </template>
            </i18n-t>
          </label>
        </div>
        <small v-if="erreursInscription.accepte_cgu" class="mnr-erreur">
          {{ erreursInscription.accepte_cgu }}
        </small>
        <TurnstileWidget ref="widget" v-model="turnstile" />
        <small v-if="erreursInscription.turnstile" class="mnr-erreur">
          {{ erreursInscription.turnstile }}
        </small>
        <p v-if="erreursInscription.__all__" class="mnr-erreur">
          {{ erreursInscription.__all__ }}
        </p>
        <Button type="submit" :label="t('inscription.envoyer')" :loading="envoiInscription" />
      </form>

      <form
        class="mnr-acces-bloc"
        novalidate
        data-test="bloc-connexion"
        aria-labelledby="titre-connexion"
        @submit.prevent="demanderCode"
      >
        <h2 id="titre-connexion">{{ t('acces.deja_inscrit') }}</h2>
        <p>{{ t('connexion.intro') }}</p>
        <div class="mnr-champ">
          <label for="email-connexion">{{ t('commun.email') }}</label>
          <InputText
            id="email-connexion"
            v-model="emailConnexion"
            type="email"
            autocomplete="email"
            data-test="email-connexion"
            :invalid="!!erreursConnexion.email"
          />
          <small v-if="erreursConnexion.email" class="mnr-erreur">
            {{ erreursConnexion.email }}
          </small>
        </div>
        <p v-if="erreursConnexion.__all__" class="mnr-erreur">{{ erreursConnexion.__all__ }}</p>
        <Button
          type="submit"
          :label="t('connexion.recevoir_code')"
          :loading="envoiConnexion"
          :severity="inscriptionDabord ? 'secondary' : undefined"
        />
      </form>
    </div>
  </section>
</template>

<style scoped>
.mnr-acces-blocs {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
  gap: 24px;
  align-items: start;
}
.mnr-acces-connexion-dabord [data-test='bloc-connexion'] {
  order: -1;
}
.mnr-acces-bloc {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px;
  border: 1px solid var(--mnr-bordure);
  border-radius: 12px;
  background: #fff;
}
.mnr-acces-bloc h2 {
  margin: 0;
  font-size: 1.25rem;
}
.mnr-acces-bloc p {
  margin: 0;
}
.mnr-acces-aide {
  color: var(--mnr-texte-doux);
}
</style>
