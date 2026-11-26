# Design: Milestone M7 — Custom Vue ClipViewer Component & Canvas Tests

## Context

See `proposal.md` and `ADR-0004`.

## Goals / Non-Goals

**Goals:**
- Normalized `[0.0, 1.0]` coordinate math decoupled from CSS pixel dimensions via `canvas.getBoundingClientRect()` so redaction boxes stay aligned across responsive viewport widths.
- Clean `jsdom` testability in Vitest (gracefully handling `HTMLCanvasElement.getContext("2d")` returning `null` in `jsdom` unless mocked, and mocking `getBoundingClientRect()` cleanly in tests).

**Non-Goals:**
- Server API calls inside `ClipViewer.vue` — `ClipViewer` is a pure controlled/presentational component (`props` down, `emit` up) so it is reusable and trivially unit-testable!

## Decisions

### 1. Controlled `boxes` Prop + `update:boxes` Emit (`v-model:boxes`)
`ClipViewer` accepts `boxes: EditableRedactionBox[]` and emits `update:boxes` on completed draw, move, or delete operations, while rendering live in-progress drag state (`draftBox` / `movingState`) smoothly at 60fps on `<canvas>` via `watch` + `onMounted`.

### 2. TDD Commit Sequence
1. Commit `frontend/src/__tests__/ClipViewer.spec.ts` testing frame-step scrubbing, marker click seeking, drawing a new box, moving an existing box, deleting a selected box, and read-only (`editable=false`) guard (`test(m7): add failing clip viewer scrubber, canvas box editor, and marker tests`).
2. Implement `frontend/src/components/ClipViewer.vue`, verify `make test`, `make lint`, `make typecheck`, and `npm run build` pass, and commit (`feat(m7): implement custom clip viewer with canvas redaction editor and scrubber`).
3. Write `learn/07-vue-components-canvas-and-testing.md` and commit (`docs(learn): add lesson 07 vue template refs, canvas events, and vitest`).

## Risks / Trade-offs

- **[`jsdom` lacks native 2D Canvas implementation]** → Guarding `const ctx = canvasEl.value?.getContext("2d"); if (!ctx) return;` prevents `jsdom` warnings while allowing Vitest spies on `getContext` or pure state/emit assertions.
