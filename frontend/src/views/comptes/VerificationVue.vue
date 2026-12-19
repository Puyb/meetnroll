<script setup lang="ts">
import Button from 'primevue/button'
import { onMounted, ref } from 'vue'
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

const code = ref(typeof route.params.key === 'string' ? route.params.key : '')
const erreur = ref('')
const envoi = ref(false)

async function verifier() {
  erreur.value = ''
  envoi.value = true
  try {
    const reponse = await auth.verifierEmail(code.value.trim())
    if (reponse.status === 200) await allerVers(routeur, route.query.next)
    else erreur.value = erreursAllauth(reponse).key ?? t('commun.code_invalide')
  } finally {
    envoi.value = false
  }
}

onMounted(() => {
  if (code.value) void verifier()
})
</script>

<template>
  <section class="mnr-formulaire-etroit">
    <h1>{{ t('verification.titre') }}</h1>
    <form novalidate @submit.prevent="verifier">
      <p>{{ t('verification.intro') }}</p>
      <ChampCode v-model="code" :erreur="erreur" />
      <Button type="submit" :label="t('commun.valider')" :loading="envoi" />
    </form>
  </section>
</template>
