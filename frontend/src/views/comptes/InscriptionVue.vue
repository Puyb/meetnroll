<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { erreursAllauth } from '@/api/allauth'
import ChampCode from '@/components/comptes/ChampCode.vue'
import { allerVers } from '@/navigation'
import TurnstileWidget from '@/components/TurnstileWidget.vue'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const routeur = useRouter()

// Invitation d'un organisateur (fiche 7.2) : adresse preremplie
const email = ref(typeof route.query.email === 'string' ? route.query.email : '')
const majeur = ref(false)
const accepteCgu = ref(false)
const code = ref('')
const etape = ref<'formulaire' | 'code'>('formulaire')
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)
const turnstile = ref('')
const widget = ref<InstanceType<typeof TurnstileWidget> | null>(null)

async function inscrire() {
  erreurs.value = {}
  if (!majeur.value) {
    erreurs.value = { majeur: t('inscription.majeur_requis') }
    return
  }
  envoi.value = true
  try {
    const reponse = await auth.inscrire(
      email.value,
      majeur.value,
      turnstile.value,
      accepteCgu.value,
    )
    widget.value?.reinitialiser()
    if (reponse.status === 400) erreurs.value = erreursAllauth(reponse)
    else if (auth.verificationEnAttente) etape.value = 'code'
    else if (auth.connecte) await allerVers(routeur, route.query.next)
  } finally {
    envoi.value = false
  }
}

async function verifier() {
  erreurs.value = {}
  envoi.value = true
  try {
    const reponse = await auth.verifierEmail(code.value.trim())
    if (reponse.status === 200) await allerVers(routeur, route.query.next)
    else erreurs.value = { key: erreursAllauth(reponse).key ?? t('commun.code_invalide') }
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('inscription.titre') }}</h1>

    <form v-if="etape === 'formulaire'" novalidate @submit.prevent="inscrire">
      <p>{{ t('inscription.intro') }}</p>
      <div class="mnr-champ">
        <label for="email">{{ t('commun.email') }}</label>
        <InputText
          id="email"
          v-model="email"
          type="email"
          autocomplete="email"
          data-test="email"
          :invalid="!!erreurs.email"
        />
        <small v-if="erreurs.email" class="mnr-erreur">{{ erreurs.email }}</small>
      </div>
      <div class="mnr-champ mnr-case">
        <Checkbox v-model="majeur" input-id="majeur" binary data-test="majeur" />
        <label for="majeur">{{ t('inscription.majeur') }}</label>
      </div>
      <small v-if="erreurs.majeur" class="mnr-erreur" data-test="erreur-majeur">
        {{ erreurs.majeur }}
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
      <small v-if="erreurs.accepte_cgu" class="mnr-erreur">{{ erreurs.accepte_cgu }}</small>
      <TurnstileWidget ref="widget" v-model="turnstile" />
      <small v-if="erreurs.turnstile" class="mnr-erreur">{{ erreurs.turnstile }}</small>
      <p v-if="erreurs.__all__" class="mnr-erreur">{{ erreurs.__all__ }}</p>
      <Button type="submit" :label="t('inscription.envoyer')" :loading="envoi" />
      <p>
        <RouterLink :to="{ path: '/connexion', query: route.query }">
          {{ t('inscription.deja_inscrit') }}
        </RouterLink>
      </p>
    </form>

    <form v-else novalidate data-test="etape-code" @submit.prevent="verifier">
      <p>{{ t('inscription.code_envoye', { email }) }}</p>
      <ChampCode v-model="code" :erreur="erreurs.key" />
      <Button type="submit" :label="t('commun.valider')" :loading="envoi" />
    </form>
  </section>
</template>
