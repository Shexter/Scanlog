<script setup lang="ts">
const disclaimer =
  "Portfolio project. Synthetic and public data only. Not for clinical use.";
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <h1>ScanLog</h1>
      <p>Point-of-Care Ultrasound Training Logbook &amp; QA Review</p>
    </header>

    <main class="app-main">
      <p>ScanLog workspace initialized.</p>
    </main>

    <footer class="app-footer">
      <small>{{ disclaimer }}</small>
    </footer>
  </div>
</template>
