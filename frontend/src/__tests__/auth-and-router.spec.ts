import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest } from "../api/client";
import { createAppRouter } from "../router";
import { useAuthStore } from "../stores/auth";

describe("M6 Vue API client, Pinia auth store, and role router guards", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    document.cookie = "csrftoken=test-csrf-token-123";
    vi.restoreAllMocks();
  });

  it("attaches credentials: include and X-CSRFToken header on unsafe requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await apiRequest("/auth/logout/", { method: "POST" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [, init] = fetchSpy.mock.calls[0]!;
    expect(init?.credentials).toBe("include");
    const headers = new Headers(init?.headers);
    expect(headers.get("X-CSRFToken")).toBe("test-csrf-token-123");
  });

  it("redirects unauthenticated visitors on /learner to /login and blocks Learner from /director", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Not authenticated" }), { status: 403 }),
    );

    const router = createAppRouter();
    await router.push("/learner");
    await router.isReady();
    expect(router.currentRoute.value.path).toBe("/login");
    expect(router.currentRoute.value.query.next).toBe("/learner");

    // Simulate logged-in Learner attempting to access Director-only route
    const auth = useAuthStore();
    auth.user = {
      id: "11111111-1111-1111-1111-111111111111",
      username: "dr_resident",
      email: "resident@example.org",
      first_name: "Maya",
      last_name: "Lin",
      role: "learner",
      groups: ["learner"],
    };
    auth.initialized = true;

    await router.push("/director");
    expect(router.currentRoute.value.path).toBe("/forbidden");

    await router.push("/learner");
    expect(router.currentRoute.value.path).toBe("/learner");
  });
});
