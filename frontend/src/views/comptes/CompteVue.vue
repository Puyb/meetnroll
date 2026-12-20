<script setup lang="ts">
import MesDonnees from '@/components/comptes/MesDonnees.vue'
import PreferencesEmails from '@/components/comptes/PreferencesEmails.vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { erreursAllauth } from '@/api/allauth'
import ChampCode from '@/components/comptes/ChampCode.vue'
import { LANGUES, type Langue } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const routeur = useRouter()

const nouvelEmail = ref('')
const code = ref('')
const codeEnvoye = ref(false)
const erreurs = ref<Record<string, string>>({})
const message = ref('')

const libellesLangues = computed<Record<Langue, string>>(() => ({
  fr: t('langues.fr'),
  en: t('langues.en'),
}))

async function changerEmail() {
  erreurs.value = {}
  const reponse = await auth.changerEmail(nouvelEmail.value)
  if (reponse.status === 400) erreurs.value = erreursAllauth(reponse)
  else codeEnvoye.value = true
}

async function verifierNouvelEmail() {
  erreurs.value = {}
  const reponse = await auth.verifierEmail(code.value.trim())
  if (reponse.status === 200) {
    await auth.chargerMoi()
    codeEnvoye.value = false
    nouvelEmail.value = ''
    code.value = ''
    message.value = t('compte.email_modifie')
  } else {
    erreurs.value = { key: erreursAllauth(reponse).key ?? t('commun.code_invalide') }
  }
}

async function choisirLangue(evenement: Event) {
  await auth.enregistrerLangue((evenement.target as HTMLSelectElement).value as Langue)
}

async function deconnecter() {
  await auth.deconnecter()
  await routeur.push('/')
}
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('compte.titre') }}</h1>
    <p v-if="message" class="mnr-succes" data-test="message">{{ message }}</p>

    <h2>{{ t('commun.email') }}</h2>
    <p data-test="email-actuel">{{ auth.moi?.email }}</p>
    <form v-if="!codeEnvoye" novalidate @submit.prevent="changerEmail">
      <div class="mnr-champ">
        <label for="nouvel-email">{{ t('compte.nouvel_email') }}</label>
        <InputText
          id="nouvel-email"
          v-model="nouvelEmail"
          type="email"
          autocomplete="email"
          :invalid="!!erreurs.email"
        />
        <small v-if="erreurs.email" class="mnr-erreur">{{ erreurs.email }}</small>
      </div>
      <Button type="submit" severity="secondary" :label="t('compte.changer_email')" />
    </form>
    <form v-else novalidate @submit.prevent="verifierNouvelEmail">
      <p>{{ t('compte.code_envoye', { email: nouvelEmail }) }}</p>
      <ChampCode v-model="code" :erreur="erreurs.key" />
      <Button type="submit" :label="t('commun.valider')" />
    </form>

    <h2>{{ t('compte.langue_emails') }}</h2>
    <div class="mnr-champ">
      <label for="langue-emails">{{ t('compte.langue_emails_aide') }}</label>
      <select id="langue-emails" :value="auth.moi?.langue" @change="choisirLangue">
        <option v-for="langue in LANGUES" :key="langue" :value="langue">
          {{ libellesLangues[langue] }}
        </option>
      </select>
    </div>

    <PreferencesEmails />

    <h2>{{ t('compte.session') }}</h2>
    <Button
      severity="secondary"
      :label="t('compte.deconnexion')"
      data-test="deconnexion"
      @click="deconnecter"
    />
    <MesDonnees />
  </section>
</template>
