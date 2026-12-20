<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, erreursDeChamps } from '@/api/client'

/** Adresse courte et stable de la lignee de courses (fiche 8.3), par exemple /24h-du-mans. */
const props = defineProps<{ uid: string }>()
const { t } = useI18n()
const actuel = ref<string | null>(null)
const url = ref<string | null>(null)
const saisie = ref('')
const erreur = ref('')
const enregistre = ref(false)

onMounted(async () => {
  const { data } = await api.GET('/api/v1/courses/{uid}/alias', {
    params: { path: { uid: props.uid } },
  })
  actuel.value = data?.slug ?? null
  url.value = data?.url ?? null
  saisie.value = actuel.value ?? ''
})

async function enregistrer() {
  erreur.value = ''
  enregistre.value = false
  const { data, error } = await api.PUT('/api/v1/courses/{uid}/alias', {
    params: { path: { uid: props.uid } },
    body: { slug: saisie.value },
  })
  if (data) {
    actuel.value = data.slug ?? null
    url.value = data.url ?? null
    enregistre.value = true
  } else {
    const champs = erreursDeChamps(error)
    erreur.value = champs.slug ?? champs.__all__ ?? t('alias.erreur')
  }
}

async function supprimer() {
  await api.DELETE('/api/v1/courses/{uid}/alias', { params: { path: { uid: props.uid } } })
  actuel.value = url.value = null
  saisie.value = ''
}
</script>

<template>
  <div class="mnr-bloc" data-test="bloc-alias">
    <h2>{{ t('alias.titre') }}</h2>
    <p class="mnr-aide">{{ t('alias.aide') }}</p>
    <p v-if="url" data-test="alias-actuel">
      <a :href="url">{{ url }}</a>
    </p>
    <form class="mnr-alias" novalidate @submit.prevent="enregistrer">
      <label for="alias-slug" class="mnr-prefixe">/</label>
      <InputText
        id="alias-slug"
        v-model="saisie"
        :placeholder="t('alias.exemple')"
        :invalid="!!erreur"
        data-test="alias-slug"
      />
      <Button
        type="submit"
        :label="t('alias.enregistrer')"
        size="small"
        data-test="alias-enregistrer"
      />
      <Button
        v-if="actuel"
        :label="t('alias.supprimer')"
        size="small"
        severity="danger"
        text
        data-test="alias-supprimer"
        @click="supprimer"
      />
    </form>
    <small v-if="erreur" class="mnr-erreur" data-test="alias-erreur">{{ erreur }}</small>
    <small v-if="enregistre" role="status">{{ t('alias.enregistre') }}</small>
  </div>
</template>

<style scoped>
.mnr-alias {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.mnr-aide {
  color: var(--mnr-texte-doux);
}
</style>
