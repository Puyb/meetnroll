<script setup lang="ts">
import EnTete from '@/components/EnTete.vue'
import BandeauCgu from '@/components/BandeauCgu.vue'
import PiedDePage from '@/components/PiedDePage.vue'
</script>

<template>
  <div class="mnr-app">
    <EnTete />
    <main class="mnr-principal mnr-conteneur">
      <BandeauCgu />
      <RouterView />
    </main>
    <PiedDePage />
  </div>
</template>

<style scoped>
.mnr-app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.mnr-principal {
  flex: 1;
  padding-top: 24px;
  padding-bottom: 24px;
}
</style>
