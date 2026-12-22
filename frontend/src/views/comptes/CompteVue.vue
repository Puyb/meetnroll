<script setup lang="ts">
import MesDonnees from '@/components/comptes/MesDonnees.vue'
import PreferencesEmails from '@/components/comptes/PreferencesEmails.vue'
import Button from 'primevue/button'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { LANGUES, nomNatif, type Langue } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const routeur = useRouter()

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

    <h2>{{ t('commun.email') }}</h2>
    <p data-test="email-actuel">{{ auth.moi?.email }}</p>
    <p class="mnr-doux">{{ t('compte.email_fixe') }}</p>

    <h2>{{ t('compte.langue_emails') }}</h2>
    <div class="mnr-champ">
      <label for="langue-emails">{{ t('compte.langue_emails_aide') }}</label>
      <select id="langue-emails" :value="auth.moi?.langue" @change="choisirLangue">
        <option v-for="langue in LANGUES" :key="langue" :value="langue">
          {{ nomNatif(langue) }}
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

<style scoped>
.mnr-doux {
  color: var(--mnr-texte-doux);
}
</style>
