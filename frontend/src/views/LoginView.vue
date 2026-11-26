<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";

const authStore = useAuthStore();
const router = useRouter();
const route = useRoute();

const username = ref("");
const password = ref("");

async function submitLogin(): Promise<void> {
  try {
    await authStore.login(username.value, password.value);
    const next = typeof route.query.next === "string" ? route.query.next : authStore.defaultHomeRoute;
    await router.push(next);
  } catch {
    // Error message stored in authStore.error
  }
}

function fillDemoPersona(roleUser: string): void {
  username.value = roleUser;
  password.value = "scanlog-demo-2026!";
}
</script>

<template>
  <section class="login-wrap">
    <div class="panel login-panel">
      <h1>Sign in to ScanLog</h1>
      <p class="subtitle">
        Point-of-care ultrasound logbook, pixel de-identification quarantine, and QA review.
      </p>

      <form class="login-form" @submit.prevent="submitLogin">
        <div class="field">
          <label for="login-username">Username</label>
          <input
            id="login-username"
            v-model="username"
            class="input"
            type="text"
            autocomplete="username"
            required
          />
        </div>

        <div class="field">
          <label for="login-password">Password</label>
          <input
            id="login-password"
            v-model="password"
            class="input"
            type="password"
            autocomplete="current-password"
            required
          />
        </div>

        <p v-if="authStore.error" class="error-msg" role="alert">
          {{ authStore.error }}
        </p>

        <button type="submit" class="btn btn-primary submit-btn" :disabled="authStore.loading">
          {{ authStore.loading ? "Signing in..." : "Sign in" }}
        </button>
      </form>

      <div class="demo-accounts">
        <p class="demo-label">Seeded demo accounts:</p>
        <div class="demo-buttons">
          <button type="button" class="btn" @click="fillDemoPersona('demo_learner')">
            Learner
          </button>
          <button type="button" class="btn" @click="fillDemoPersona('demo_reviewer')">
            Reviewer
          </button>
          <button type="button" class="btn" @click="fillDemoPersona('demo_director')">
            Program Director
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.login-wrap {
  max-width: 440px;
  margin: 3rem auto;
}

.login-panel h1 {
  margin: 0 0 0.4rem;
  font-size: 1.4rem;
}

.subtitle {
  margin: 0 0 1.5rem;
  color: var(--text-secondary);
  font-size: 0.9375rem;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.field label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text-secondary);
}

.submit-btn {
  width: 100%;
  margin-top: 0.25rem;
}

.error-msg {
  margin: 0;
  padding: 0.55rem 0.75rem;
  border-radius: var(--radius-sm);
  background: var(--status-danger-bg);
  border: 1px solid var(--status-danger);
  color: var(--status-danger);
  font-size: 0.875rem;
}

.demo-accounts {
  margin-top: 1.5rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border-subtle);
}

.demo-label {
  margin: 0 0 0.6rem;
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.demo-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
