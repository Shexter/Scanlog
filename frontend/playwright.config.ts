import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "on-first-retry",
    viewport: { width: 1200, height: 760 },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command:
        "bash -c 'cd ../backend && DATABASE_URL=sqlite:///e2e_db.sqlite3 USE_S3=false CELERY_TASK_ALWAYS_EAGER=true uv run python manage.py migrate --noinput && DATABASE_URL=sqlite:///e2e_db.sqlite3 USE_S3=false CELERY_TASK_ALWAYS_EAGER=true uv run python manage.py seed_demo && DATABASE_URL=sqlite:///e2e_db.sqlite3 USE_S3=false CELERY_TASK_ALWAYS_EAGER=true uv run python manage.py runserver 127.0.0.1:8000 --noreload'",
      url: "http://127.0.0.1:8000/api/health/",
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "VITE_PROXY_TARGET=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173/login",
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
});
