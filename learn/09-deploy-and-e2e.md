# Lesson 09: Seeded Demo Environments, Playwright E2E & Split-Origin Cookie Deployment

## 1. Concepts (Bridged from Next.js / FastAPI Lifespan & Vercel Deployments)

1. **Custom Django Management Commands (`python manage.py seed_demo`)**
   - Any Python module at `<app>/management/commands/<name>.py` subclassing `BaseCommand` (`backend/accounts/management/commands/seed_demo.py:51`) automatically registers as `python manage.py <name>` and is callable in Python tests via `django.core.management.call_command("seed_demo")`!
   - Using `update_or_create(...)` + existence checks makes `seed_demo` **idempotent**: running it on every container boot (`docker-compose.yml:65`, `render.yaml:10`) guarantees demo accounts exist without duplicating clips.
2. **Playwright Full-Stack E2E vs Vitest + `jsdom`**
   - Vitest + `@vue/test-utils` (`M6`–`M8`) mocks `fetch` inside Node `jsdom`—fast (~500ms), great for component logic, blind to real CORS/CSRF headers or SQL transactions.
   - Playwright (`frontend/playwright.config.ts` + `frontend/e2e/scanlog.spec.ts`) boots **real Django + real Vite + real Headless Chromium**, testing real `HttpOnly` `sessionid` cookies, CSRF rotation on login, redaction confirmation, rubric scoring, and audit persistence across all three user roles!
3. **Keeping `SameSite=Lax` Cookies Alive Across Split Frontend/Backend Cloud Hosts**
   - When `scanlog.vercel.app` (Vue SPA) talks to `scanlog-api.onrender.com` (Django), direct cross-domain `fetch("https://scanlog-api.onrender.com/api/...")` turns cookies into **third-party cookies**, which Safari ITP and Chrome third-party cookie restrictions block unless you own a custom parent domain (`app.example.com` + `api.example.com`).
   - Look at `frontend/vercel.json:2-7`: rewriting `/api/:path*` → `https://scanlog-api.onrender.com/api/:path*` at Vercel's edge CDN makes the browser see **100% first-party same-origin requests** (`https://scanlog.vercel.app/api/...`), keeping `SameSite=Lax` + `HttpOnly` cookies rock-solid even on free `.vercel.app` + `.onrender.com` subdomains!

---

## 2. Code Tour (`file:line`)

1. `backend/accounts/management/commands/seed_demo.py:51-174` — Idempotently provisions `demo_director`, `demo_reviewer`, and `demo_learner`, cohort `"UBC EM POCUS 2026–2027"`, 4 `ScanType`s + `Rubric`s + illustrative thresholds, 1 confirmed+scored Lung clip, and 1 quarantined FAST clip with burned-in synthetic PHI.
2. `frontend/playwright.config.ts:19-34` — Multi-server `webServer` array booting Django (`:8000` health-checked at `/api/health/`) and Vite (`:5173`) automatically before running Chromium tests.
3. `frontend/e2e/scanlog.spec.ts:14-54` — Multi-persona E2E journey: `demo_reviewer` confirms redaction & submits rubric score → `demo_learner` verifies `1 / 25 passed` progress → `demo_director` verifies `redaction.confirmed` in the Audit Log.
4. `render.yaml:1-63`, `fly.toml:1-31`, & `frontend/vercel.json:1-12` — Production blueprints running `gunicorn`, `celery worker`, and `celery beat` from the same `backend/Dockerfile` image.
5. `.github/workflows/ci.yml:87-118` — Dedicated GitHub Actions `e2e` job running Chromium Playwright on every PR/push.

---

## 3. Trace the E2E Browser Journey

Follow `frontend/e2e/scanlog.spec.ts:16-54`:

1. Chromium navigates to `http://127.0.0.1:5173/login`.
2. Clicking **Reviewer** populates `demo_reviewer` credentials; clicking **Sign in** calls `GET /api/auth/csrf/` → `POST /api/auth/login/` → `GET /api/auth/csrf/` (rotating CSRF) and routes to `/reviewer`.
3. Reviewer clicks **Open QA Workbench** on `demo_quarantined_fast_ruq.mp4`, clicks **Confirm Redaction** (`POST /api/clips/<id>/confirm-redaction/`), and clicks **Submit Rubric Score** (`POST /api/clips/<id>/review/`).
4. Reviewer signs out (`POST /api/auth/logout/`), Learner signs in, and `/learner` renders updated `1 / 25 passed` progress bars.
5. Learner signs out, Program Director signs in, and `/director` renders the `redaction.confirmed` row inside the immutable Audit Log.

---

## 4. Why It's Built This Way

- **One `backend/Dockerfile`, Three Process Types (`app`, `worker`, `beat`)**: Twelve-factor apps ship a single immutable container image for Gunicorn, Celery Worker, and Celery Beat (`fly.toml:14-17`, `render.yaml`), eliminating dependency skew between web and worker nodes.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Run Playwright in UI / trace mode
Run `cd frontend && npx playwright test --trace on` and inspect `npx playwright show-report`. Notice every network request (`Cookie: sessionid=...`, `X-CSRFToken`) recorded on the timeline!

<details>
<summary>Solution</summary>

Playwright's trace viewer snapshots DOM + network headers at every click—making CSRF or cookie mismatches trivial to diagnose compared to reading console logs.
</details>

### Exercise 2: Verify `seed_demo` idempotency
Run `make seed && make seed` twice in a row and check clip count via `cd backend && uv run python manage.py shell -c "from scans.models import Clip; print(Clip.objects.count())"`.

<details>
<summary>Solution</summary>

Both runs leave exact user, cohort, scan-type, and demo clip counts unchanged (`tests/test_seed_demo.py:25-41`).
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why do Safari and modern browsers break cross-domain session cookies between `frontend.vercel.app` and `backend.onrender.com`, and how does `vercel.json` solve it cleanly?**
<details>
<summary>Answer</summary>

`.vercel.app` and `.onrender.com` are distinct eTLD+1 sites on the Public Suffix List, so cross-origin cookies are treated as third-party cookies and blocked by Safari ITP even with `SameSite=None; Secure`. Edge-rewriting `/api/:path*` in `vercel.json` proxies API traffic under the frontend's origin so cookies stay first-party `SameSite=Lax`.
</details>

2. **Why should Gunicorn, Celery Worker, and Celery Beat run from the exact same Docker image in production?**
<details>
<summary>Answer</summary>

Celery tasks import Django models, `services.py`, and serializer/validation code. Building separate images risks version drift where the web container enqueues task signatures or schema columns a stale worker image doesn't have yet.
</details>

3. **What makes `seed_demo` safe to run inside container startup scripts on redeploy?**
<details>
<summary>Answer</summary>

Every write uses `update_or_create` keyed on natural unique slugs (`username`, `Cohort.slug`, `ScanType.code`) or checks `Clip.objects.filter(...).exists()` before inserting sample clips.
</details>

4. **What bug class does a single Playwright E2E test catch that 100% backend `pytest` + 100% frontend `Vitest` unit coverage still misses?**
<details>
<summary>Answer</summary>

Cross-layer integration bugs: Vite proxy misroutes, browser cookie `SameSite`/`HttpOnly`/CSRF rotation mismatches, real `multipart/form-data` boundary serialization, and actual router navigation timing against live HTTP latencies.
</details>

5. **Why does `render.yaml` run `python manage.py collectstatic --noinput` before launching `gunicorn`?**
<details>
<summary>Answer</summary>

In production (`DEBUG=False`), Django does not serve static assets (`/admin/` CSS/JS, Swagger UI assets) automatically; `collectstatic` gathers static files into `STATIC_ROOT` where `WhiteNoiseMiddleware` serves them with compressed immutable cache headers.
</details>
