import {
  createMemoryHistory,
  createRouter,
  createWebHistory,
  type RouteRecordRaw,
  type Router,
} from "vue-router";
import type { UserRole } from "@/api/client";
import { useAuthStore } from "@/stores/auth";
import ClipDetailView from "@/views/ClipDetailView.vue";
import DirectorConsoleView from "@/views/DirectorConsoleView.vue";
import ForbiddenView from "@/views/ForbiddenView.vue";
import LearnerDashboardView from "@/views/LearnerDashboardView.vue";
import LoginView from "@/views/LoginView.vue";
import ReviewerQueueView from "@/views/ReviewerQueueView.vue";

declare module "vue-router" {
  interface RouteMeta {
    public?: boolean;
    roles?: UserRole[];
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: "/login",
    name: "login",
    component: LoginView,
    meta: { public: true },
  },
  {
    path: "/learner",
    name: "learner-dashboard",
    component: LearnerDashboardView,
    meta: { roles: ["learner", "program_director"] },
  },
  {
    path: "/reviewer",
    name: "reviewer-queue",
    component: ReviewerQueueView,
    meta: { roles: ["reviewer", "program_director"] },
  },
  {
    path: "/director",
    name: "director-console",
    component: DirectorConsoleView,
    meta: { roles: ["program_director"] },
  },
  {
    path: "/clips/:id",
    name: "clip-detail",
    component: ClipDetailView,
  },
  {
    path: "/forbidden",
    name: "forbidden",
    component: ForbiddenView,
  },
  {
    path: "/:pathMatch(.*)*",
    redirect: () => {
      const auth = useAuthStore();
      return auth.isAuthenticated ? auth.defaultHomeRoute : "/login";
    },
  },
];

export function createAppRouter(memory = import.meta.env.MODE === "test"): Router {
  const router = createRouter({
    history: memory ? createMemoryHistory() : createWebHistory(),
    routes,
  });

  router.beforeEach(async (to) => {
    const auth = useAuthStore();
    if (!auth.initialized) {
      await auth.bootstrap();
    }

    if (to.meta.public) {
      if (auth.isAuthenticated && to.name === "login") {
        return auth.defaultHomeRoute;
      }
      return true;
    }

    if (!auth.isAuthenticated) {
      return { path: "/login", query: { next: to.fullPath } };
    }

    const allowedRoles = to.meta.roles;
    if (allowedRoles && auth.user && !allowedRoles.includes(auth.user.role)) {
      return { path: "/forbidden" };
    }

    return true;
  });

  return router;
}
