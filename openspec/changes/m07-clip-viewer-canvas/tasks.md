# Tasks: Milestone M7 — Custom Vue ClipViewer Component & Canvas Tests

## 1. TDD Red Phase (Failing Component Tests)

- [x] 1.1 Write `frontend/src/__tests__/ClipViewer.spec.ts` testing frame stepping, timestamped marker seeking, canvas box drawing, box dragging/moving, box deletion, and `editable=false` read-only protection; confirm `vitest run` fails and commit (`test(m7): add failing clip viewer scrubber, canvas box editor, and marker tests`)

## 2. TDD Green Phase (`ClipViewer.vue`)

- [ ] 2.1 Implement `frontend/src/components/ClipViewer.vue`, verifying `make test`, `make lint`, `make typecheck`, and `cd frontend && npm run build` exit `0`, then commit (`feat(m7): implement custom clip viewer with canvas redaction editor and scrubber`)

## 3. Learning Harness (Lesson 07)

- [ ] 3.1 Write `learn/07-vue-components-canvas-and-testing.md` (template `ref` vs `useRef`, `defineProps`/`defineEmits` vs React callbacks, `<canvas>` coordinate normalization, Vitest + `@vue/test-utils` async DOM flushing, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 07 vue template refs, canvas events, and vitest`)
