<script setup lang="ts">
import { storeToRefs } from "pinia";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";

const authStore = useAuthStore();
// LEARN: storeToRefs preserves Vue reactivity when destructuring Pinia state/getters!
const { user, isAuthenticated, isLearner, isReviewer, isProgramDirector } =
  storeToRefs(authStore);
const router = useRouter();

const disclaimer =
  "Portfolio project. Synthetic and public data only. Not for clinical use.";

async function handleLogout(): Promise<void> {
  await authStore.logout();
  await router.push("/login");
}
</script>

<template>
  <div class="shell">
    <a href="#main-content" class="skip-link">Skip to main content</a>
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand-group">
          <svg
            class="brand-icon"
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            aria-hidden="true"
          >
            <path d="M12 3L4 20h16L12 3z" />
            <path d="M8.5 14a5 5 0 0 1 7 0" />
          </svg>
          <span class="brand-name">ScanLog</span>
        </div>

        <nav v-if="isAuthenticated" class="nav-links" aria-label="Primary">
          <RouterLink v-if="isLearner || isProgramDirector" to="/learner">
            My Logbook
          </RouterLink>
          <RouterLink v-if="isReviewer || isProgramDirector" to="/reviewer">
            Review Queue
          </RouterLink>
          <RouterLink v-if="isProgramDirector" to="/director">
            Program Console
          </RouterLink>
        </nav>

        <div v-if="isAuthenticated && user" class="user-controls">
          <span class="badge">{{ user.role.replace("_", " ") }}</span>
          <span class="username">{{ user.username }}</span>
          <button type="button" class="btn" @click="handleLogout">
            Sign out
          </button>
        </div>
      </div>
    </header>

    <main id="main-content" tabindex="-1" class="main-area">
      <slot />
    </main>

    <footer class="footer-bar">
      <small>{{ disclaimer }}</small>
    </footer>
  </div>
</template>

<style scoped>
.skip-link {
  position: absolute;
  left: -9999px;
  top: 0.5rem;
  z-index: 1000;
  padding: 0.5rem 0.9rem;
  background: var(--accent-primary);
  color: var(--bg-canvas);
  font-weight: 600;
  border-radius: var(--radius-sm);
  text-decoration: none;
}

.skip-link:focus {
  left: 1rem;
}

.shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.topbar {
  background: var(--bg-panel);
  border-bottom: 1px solid var(--border-subtle);
}

.topbar-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 0.75rem 1.5rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
}

.brand-group {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.brand-icon {
  color: var(--accent-primary);
}

.brand-name {
  font-size: 1.125rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 1.25rem;
}

.nav-links a {
  color: var(--text-secondary);
  text-decoration: none;
  font-weight: 500;
  padding: 0.35rem 0.6rem;
  border-radius: var(--radius-sm);
}

.nav-links a.router-link-active {
  color: var(--text-primary);
  background: var(--bg-elevated);
}

.user-controls {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.username {
  color: var(--text-secondary);
  font-size: 0.875rem;
}

.main-area {
  flex: 1;
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 1.75rem 1.5rem;
}

.footer-bar {
  border-top: 1px solid var(--border-subtle);
  background: var(--bg-panel);
  padding: 0.75rem 1.5rem;
  text-align: center;
  color: var(--text-muted);
}
</style>
