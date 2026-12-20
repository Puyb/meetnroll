<script setup lang="ts">
import Button from 'primevue/button'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { erreursAllauth } from '@/api/allauth'
import ChampCode from '@/components/comptes/ChampCode.vue'
import { allerVers } from '@/navigation'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const routeur = useRouter()

const code = ref('')
const erreur = ref('')
const envoi = ref(false)

async function confirmer() {
  erreur.value = ''
  envoi.value = true
  try {
    const reponse = await auth.confirmerCode(code.value.trim())
    if (reponse.status === 200) await allerVers(routeur, route.query.next)
    // Code accepte, mais l'adresse n'etait pas encore verifiee (compte sans adresse allauth) :
    // allauth vient d'envoyer un code de verification, a saisir sur la page dediee.
    else if (auth.verificationEnAttente)
      await routeur.replace({ name: 'verification', query: { next: route.query.next } })
    else if (reponse.status === 409 || !auth.codeConnexionEnAttente)
      erreur.value = t('connexion.code_expire')
    else erreur.value = erreursAllauth(reponse).code ?? t('commun.code_invalide')
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('connexion.titre') }}</h1>
    <form novalidate @submit.prevent="confirmer">
      <p>{{ t('connexion.code_envoye') }}</p>
      <ChampCode v-model="code" :erreur="erreur" />
      <Button type="submit" :label="t('commun.valider')" :loading="envoi" />
      <p>
        <RouterLink :to="{ path: '/connexion', query: route.query }">
          {{ t('connexion.nouveau_code') }}
        </RouterLink>
      </p>
    </form>
  </section>
</template>
