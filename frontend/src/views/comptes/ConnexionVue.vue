<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { erreursAllauth } from '@/api/allauth'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const routeur = useRouter()

const email = ref('')
const erreurs = ref<Record<string, string>>({})
const envoi = ref(false)

async function demander() {
  erreurs.value = {}
  envoi.value = true
  try {
    const reponse = await auth.demanderCode(email.value)
    if (reponse.status === 400) erreurs.value = erreursAllauth(reponse)
    else await routeur.push({ path: '/connexion/code', query: { ...route.query } })
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('connexion.titre') }}</h1>
    <form novalidate @submit.prevent="demander">
      <p>{{ t('connexion.intro') }}</p>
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
      <p v-if="erreurs.__all__" class="mnr-erreur">{{ erreurs.__all__ }}</p>
      <Button type="submit" :label="t('connexion.recevoir_code')" :loading="envoi" />
      <p>
        <RouterLink :to="{ path: '/inscription', query: route.query }">
          {{ t('connexion.pas_de_compte') }}
        </RouterLink>
      </p>
    </form>
  </section>
</template>
