# Tasks: Milestone M3 — DRF REST API, OpenAPI & Query-Count Hygiene

## 1. TDD Red Phase (Failing API, Workflow, OpenAPI & N+1 Query Tests)

- [x] 1.1 Write `backend/tests/test_drf_api.py` asserting constant SQL query counts (`django_assert_num_queries`), redaction update/confirmation & learner 403 block, rubric review scoring & credentialing progress aggregation, threaded timestamped feedback notes, director reviewer reassignment & audit log search, and clean OpenAPI `/api/schema/` + `/api/docs/`; confirm `pytest` fails and commit (`test(m3): add failing drf api, workflow, openapi, and query-count tests`)

## 2. TDD Green Phase (Serializers, Services, ViewSets & Routers)

- [ ] 2.1 Implement serializers, explicit `services.py` functions, ViewSets, and routers across `accounts`, `credentialing`, `scans`, `reviews`, and `audit` and wire them in `backend/config/urls.py`, verifying `make test`, `make lint`, and `make typecheck` exit `0`, then commit (`feat(m3): implement drf viewsets, services, openapi schema, and query optimizations`)

## 3. Learning Harness (Lesson 03)

- [ ] 3.1 Write `learn/03-drf-api.md` (Serializers vs Pydantic, ViewSets/Routers vs `APIRouter`, `@action` permission gotchas, `select_related` vs `prefetch_related` with `django_assert_num_queries`, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 03 drf serializers, viewsets, and n+1 prevention`)
