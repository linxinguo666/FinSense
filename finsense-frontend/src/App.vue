<script setup lang="ts"></script>

<template>
  <div class="app-container">
    <main class="main-container">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.app-container {
  width: 100%;
  height: 100vh;
  margin: 0;
  padding: 0;
}

.main-container {
  width: 100%;
  height: 100%;
  overflow-y: auto;
}
</style>
