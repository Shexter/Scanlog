import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { nextTick } from "vue";
import { describe, expect, it, vi } from "vitest";
import App from "../App.vue";
import { createAppRouter } from "../router";
import { useAuthStore } from "../stores/auth";

describe("App shell", () => {
  it("renders ScanLog branding, non-clinical disclaimer, and updates topbar reactively on login", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Anonymous" }), { status: 403 }),
    );
    const pinia = createPinia();
    setActivePinia(pinia);
    const router = createAppRouter(true);
    const wrapper = mount(App, {
      global: {
        plugins: [pinia, router],
      },
    });
    await router.isReady();
    expect(wrapper.text()).toContain("ScanLog");
    expect(wrapper.text()).toContain(
      "Portfolio project. Synthetic and public data only. Not for clinical use.",
    );

    const authStore = useAuthStore();
    authStore.user = {
      id: "00000000-0000-0000-0000-000000000001",
      username: "demo_learner",
      email: "learner@scanlog.dev",
      first_name: "Alex",
      last_name: "Rivera",
      role: "learner",
      groups: ["learner"],
    };
    await nextTick();
    expect(wrapper.text()).toContain("My Logbook");
    expect(wrapper.text()).toContain("Sign out");
  });
});
