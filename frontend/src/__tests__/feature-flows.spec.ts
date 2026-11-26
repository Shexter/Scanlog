import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createAppRouter } from "../router";
import { useAuthStore } from "../stores/auth";
import DirectorConsoleView from "../views/DirectorConsoleView.vue";
import LearnerDashboardView from "../views/LearnerDashboardView.vue";

describe("M8 End-to-End Vue Feature Flows", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    document.cookie = "csrftoken=test-csrf-token";
    vi.restoreAllMocks();
  });

  it("LearnerDashboardView renders credentialing progress bars, illustrative note, and clips", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/credentialing/progress/")) {
        return new Response(
          JSON.stringify([
            {
              scan_type_id: "st-1",
              scan_type_code: "fast",
              scan_type_name: "FAST Exam",
              required_reviewed_scans: 25,
              is_illustrative_example: true,
              disclaimer_note: "Illustrative training example only.",
              confirmed_passing_count: 8,
              pending_count: 2,
              needs_work_count: 1,
              progress_pct: 32.0,
            },
          ]),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/scan-types/")) {
        return new Response(
          JSON.stringify({ count: 1, results: [{ id: "st-1", code: "fast", name: "FAST Exam" }] }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          count: 1,
          results: [
            {
              id: "clip-101",
              original_filename: "ruq_fast.mp4",
              scan_type_name: "FAST Exam",
              pipeline_status: "awaiting_confirmation",
              redaction_status: "quarantined",
              pipeline_timings: { total_ms: 412 },
              review: null,
              created_at: "2026-11-25T12:00:00Z",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    const auth = useAuthStore();
    auth.user = {
      id: "u-1",
      username: "learner_demo",
      email: "learner@example.org",
      first_name: "Sam",
      last_name: "Park",
      role: "learner",
      groups: ["learner"],
    };
    auth.initialized = true;

    const router = createAppRouter(true);
    const wrapper = mount(LearnerDashboardView, {
      global: { plugins: [router] },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("FAST Exam");
    expect(wrapper.text()).toContain("8 / 25");
    expect(wrapper.text()).toContain("Illustrative training example");
    expect(wrapper.text()).toContain("ruq_fast.mp4");
    expect(wrapper.find("[data-testid='export-pdf-btn']").exists()).toBe(true);
  });

  it("DirectorConsoleView renders threshold controls and searchable audit events", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/scan-types/")) {
        return new Response(
          JSON.stringify({
            count: 1,
            results: [
              {
                id: "st-fast",
                code: "fast",
                name: "FAST Exam",
                threshold: {
                  id: "th-1",
                  required_reviewed_scans: 25,
                  is_illustrative_example: true,
                  disclaimer_note: "Illustrative example",
                },
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/cohorts/")) {
        return new Response(
          JSON.stringify({
            count: 1,
            results: [{ id: "coh-1", name: "EM PGY-1", slug: "em-pgy1", learners: ["u1"], reviewers: ["u2"] }],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          count: 1,
          results: [
            {
              id: "aud-1",
              actor_username: "reviewer_jane",
              action: "redaction.confirmed",
              target_type: "clip",
              target_id: "clip-999",
              ip_address: "127.0.0.1",
              created_at: "2026-11-25T15:00:00Z",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    const wrapper = mount(DirectorConsoleView);
    await flushPromises();

    expect(wrapper.text()).toContain("redaction.confirmed");
    expect(wrapper.text()).toContain("reviewer_jane");
    expect(wrapper.text()).toContain("EM PGY-1");
  });
});
