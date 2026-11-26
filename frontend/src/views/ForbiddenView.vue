<script setup lang="ts">
import { useAuthStore } from "@/stores/auth";

const authStore = useAuthStore();
</script>

<template>
  <section class="panel forbidden-panel">
    <h1>Access Restricted</h1>
    <p>
      Your role does not have permission to open this workspace. Each role in ScanLog is
      isolated to its authorized clinical QA scope.
    </p>
    <RouterLink class="btn btn-primary" :to="authStore.defaultHomeRoute">
      Return to Home Workspace
    </RouterLink>
  </section>
</template>

<style scoped>
.forbidden-panel {
  max-width: 560px;
  margin: 2rem auto;
}

.forbidden-panel h1 {
  margin-top: 0;
}

.forbidden-panel p {
  color: var(--text-secondary);
  margin-bottom: 1.25rem;
}
</style>
