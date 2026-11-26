import { mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { describe, expect, it, vi } from "vitest";
import App from "../App.vue";
import { createAppRouter } from "../router";

describe("App shell", () => {
  it("renders ScanLog branding and non-clinical portfolio disclaimer", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Anonymous" }), { status: 403 }),
    );
    const pinia = createPinia();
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
  });
});
