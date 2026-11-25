import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import App from "../App.vue";

describe("App shell", () => {
  it("renders ScanLog branding and non-clinical portfolio disclaimer", () => {
    const wrapper = mount(App);
    expect(wrapper.text()).toContain("ScanLog");
    expect(wrapper.text()).toContain(
      "Portfolio project. Synthetic and public data only. Not for clinical use.",
    );
  });
});
