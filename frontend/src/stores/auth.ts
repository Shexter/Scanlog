import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { api, ApiError, type UserMe, type UserRole } from "@/api/client";

// LEARN: Pinia's setup-store syntax mirrors Vue <script setup>: ref() = state,
// computed() = getters, and plain functions = actions (similar to Zustand).
export const useAuthStore = defineStore("auth", () => {
  const user = ref<UserMe | null>(null);
  const initialized = ref(false);
  const loading = ref(false);
  const error = ref<string | null>(null);

  const isAuthenticated = computed(() => user.value !== null);
  const isLearner = computed(() => user.value?.role === "learner");
  const isReviewer = computed(() => user.value?.role === "reviewer");
  const isProgramDirector = computed(() => user.value?.role === "program_director");

  const defaultHomeRoute = computed(() => {
    const role: UserRole | undefined = user.value?.role;
    if (role === "program_director") return "/director";
    if (role === "reviewer") return "/reviewer";
    return "/learner";
  });

  async function bootstrap(): Promise<void> {
    if (initialized.value) return;
    loading.value = true;
    try {
      user.value = await api.fetchMe();
    } catch {
      user.value = null;
    } finally {
      initialized.value = true;
      loading.value = false;
    }
  }

  async function login(username: string, password: string): Promise<UserMe> {
    loading.value = true;
    error.value = null;
    try {
      const profile = await api.login(username, password);
      user.value = profile;
      initialized.value = true;
      return profile;
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Sign-in failed.";
      error.value = msg;
      throw err;
    } finally {
      loading.value = false;
    }
  }

  async function logout(): Promise<void> {
    try {
      await api.logout();
    } finally {
      user.value = null;
    }
  }

  return {
    user,
    initialized,
    loading,
    error,
    isAuthenticated,
    isLearner,
    isReviewer,
    isProgramDirector,
    defaultHomeRoute,
    bootstrap,
    login,
    logout,
  };
});
