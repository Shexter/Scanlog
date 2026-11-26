import { mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { describe, expect, it } from "vitest";
import AppLayout from "../components/AppLayout.vue";
import { createAppRouter } from "../router";

describe("M10 Accessibility skip-link and landmarks", () => {
  it("renders a keyboard skip-to-main-content link targeting #main-content", async () => {
    const pinia = createPinia();
    const router = createAppRouter(true);
    const wrapper = mount(AppLayout, {
      global: { plugins: [pinia, router] },
      slots: { default: "<div>Page Content</div>" },
    });

    const skipLink = wrapper.find("a.skip-link");
    expect(skipLink.exists()).toBe(true);
    expect(skipLink.attributes("href")).toBe("#main-content");
    expect(wrapper.find("main#main-content").exists()).toBe(true);
  });
});
