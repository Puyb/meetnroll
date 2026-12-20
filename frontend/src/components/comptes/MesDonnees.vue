<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { appelAllauth } from '@/api/allauth'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

/** Export et suppression du compte (fiche 4.5). */
const { t } = useI18n()
const auth = useAuthStore()
const routeur = useRouter()

const etape = ref<'repos' | 'confirmer' | 'code'>('repos')
const confirmation = ref('')
const code = ref('')
const erreur = ref('')
const courses = ref<{ uid: string; nom: string }[]>([])

async function telecharger() {
  const reponse = await fetch('/api/v1/moi/export', { credentials: 'same-origin' })
  const blob = await reponse.blob()
  const lien = document.createElement('a')
  lien.href = URL.createObjectURL(blob)
  lien.download =
    /filename="([^"]+)"/.exec(reponse.headers.get('Content-Disposition') ?? '')?.[1] ??
    'meetnroll-export.json'
  lien.click()
  URL.revokeObjectURL(lien.href)
}

async function supprimer() {
  erreur.value = ''
  courses.value = []
  const { response, error } = await api.POST('/api/v1/moi/supprimer', {
    body: { confirmation: confirmation.value },
  })
  if (response.status === 204) {
    auth.moi = null
    await routeur.push('/')
    return
  }
  if (response.status === 401) {
    // Reauthentification recente exigee : un code est envoye par e-mail (aucun mot de passe).
    await appelAllauth('POST', '/auth/reauthenticate/code/request', { email: auth.moi?.email })
    etape.value = 'code'
    return
  }
  const corps = error as unknown as { code?: string; courses?: { uid: string; nom: string }[] }
  if (corps?.code === 'course_non_terminee') courses.value = corps.courses ?? []
  else erreur.value = t('donnees.erreur')
}

async function confirmerCode() {
  erreur.value = ''
  const reponse = await appelAllauth('POST', '/auth/reauthenticate/code/confirm', {
    code: code.value,
  })
  if (reponse.status === 200) await supprimer()
  else erreur.value = t('commun.code_invalide')
}
</script>

<template>
  <section class="mnr-donnees" data-test="mes-donnees">
    <h2>{{ t('donnees.titre') }}</h2>
    <Button
      :label="t('donnees.telecharger')"
      severity="secondary"
      outlined
      data-test="telecharger"
      @click="telecharger"
    />

    <h3>{{ t('donnees.supprimer_titre') }}</h3>
    <p>{{ t('donnees.supprimer_aide') }}</p>
    <Button
      v-if="etape === 'repos'"
      :label="t('donnees.supprimer')"
      severity="danger"
      outlined
      data-test="supprimer-compte"
      @click="etape = 'confirmer'"
    />
    <form v-else-if="etape === 'confirmer'" class="mnr-colonne" @submit.prevent="supprimer">
      <label for="confirmation">{{ t('donnees.saisir') }}</label>
      <InputText
        id="confirmation"
        v-model="confirmation"
        autocomplete="off"
        data-test="confirmation"
      />
      <Button
        type="submit"
        :label="t('donnees.supprimer_definitivement')"
        severity="danger"
        :disabled="confirmation.trim().toUpperCase() !== 'SUPPRIMER'"
        data-test="confirmer-suppression"
      />
    </form>
    <form v-else class="mnr-colonne" @submit.prevent="confirmerCode">
      <p>{{ t('donnees.code_envoye') }}</p>
      <label for="code-reauth">{{ t('commun.code') }}</label>
      <InputText
        id="code-reauth"
        v-model="code"
        autocomplete="one-time-code"
        data-test="code-reauth"
      />
      <Button type="submit" :label="t('commun.valider')" severity="danger" />
    </form>
    <Message v-if="courses.length" severity="warn" data-test="courses-bloquantes">
      {{ t('donnees.course_non_terminee') }}
      <ul>
        <li v-for="c in courses" :key="c.uid">{{ c.nom }}</li>
      </ul>
    </Message>
    <small v-if="erreur" class="mnr-erreur">{{ erreur }}</small>
  </section>
</template>

<style scoped>
.mnr-donnees {
  margin-top: 32px;
  padding-top: 16px;
  border-top: 1px solid var(--mnr-bordure);
}
.mnr-colonne {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}
</style>
