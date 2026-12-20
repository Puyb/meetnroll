<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { lireConfig } from '@/config'

/**
 * Captcha Cloudflare Turnstile (fiche 4.1), mode « managed ». Sans cle de site (dev, tests),
 * ne rend rien. ``reinitialiser()`` apres chaque envoi, reussi ou non.
 */
type Turnstile = {
  render: (el: HTMLElement, options: Record<string, unknown>) => string
  reset: (id: string) => void
  remove: (id: string) => void
}
declare global {
  interface Window {
    turnstile?: Turnstile
  }
}

const jeton = defineModel<string>({ default: '' })
const cle = lireConfig().turnstileSitekey
const conteneur = ref<HTMLElement | null>(null)
let idWidget: string | null = null
const URL_SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'

function chargerScript(): Promise<void> {
  if (window.turnstile) return Promise.resolve()
  return new Promise((resolve, reject) => {
    let script = document.querySelector<HTMLScriptElement>(`script[src="${URL_SCRIPT}"]`)
    if (!script) {
      script = document.createElement('script')
      script.src = URL_SCRIPT
      script.async = true
      document.head.appendChild(script)
    }
    script.addEventListener('load', () => resolve())
    script.addEventListener('error', () => reject(new Error('turnstile')))
  })
}

onMounted(async () => {
  if (!cle || !conteneur.value) return
  await chargerScript()
  idWidget = window.turnstile!.render(conteneur.value, {
    sitekey: cle,
    appearance: 'managed',
    callback: (valeur: string) => (jeton.value = valeur),
    'expired-callback': () => (jeton.value = ''),
  })
})

onBeforeUnmount(() => {
  if (idWidget && window.turnstile) window.turnstile.remove(idWidget)
})

function reinitialiser() {
  jeton.value = ''
  if (idWidget && window.turnstile) window.turnstile.reset(idWidget)
}
defineExpose({ reinitialiser })
</script>

<template>
  <div v-if="cle" ref="conteneur" class="mnr-turnstile" data-test="turnstile"></div>
</template>
