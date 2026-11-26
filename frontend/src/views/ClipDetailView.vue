<script setup lang="ts">
import { useRoute } from "vue-router";

const route = useRoute();
</script>

<template>
  <section class="panel">
    <h1>Clip Inspection</h1>
    <p class="tabular">Clip ID: {{ route.params.id }}</p>
  </section>
</template>
