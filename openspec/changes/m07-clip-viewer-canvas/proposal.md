# Proposal: Milestone M7 — Custom Vue ClipViewer Component (Scrubber, Redaction Canvas & Markers)

## Why

Reviewers verifying burned-in PHI de-identification (`ADR-0004`) and leaving timestamped QA feedback need a purpose-built ultrasound cine loop viewer with frame-level scrubbing, play/pause controls, an interactive HTML5 `<canvas>` overlay to draw, drag/move, and delete normalized redaction boxes, and timeline feedback markers.

## What Changes

- Create `frontend/src/components/ClipViewer.vue`:
  - Synchronized `<video>` + `<canvas>` stage rendering normalized `[0, 1]` `RedactionBox` regions with an inspect-outline vs solid-blackout toggle for Reviewers.
  - Pointer-driven `<canvas>` box authoring when `editable == true`: draw new `manual` boxes, select and drag/move existing boxes within `[0, 1]` bounds, and delete the selected box via button or keyboard (`Delete`/`Backspace`).
  - Playback toolbar: Play/Pause, `-1 Frame` / `+1 Frame` stepping, range scrubber, tabular `Frame N / Total` & millisecond readout, and clickable timestamped feedback marker pins.
- Write comprehensive Vitest + `@vue/test-utils` suite (`frontend/src/__tests__/ClipViewer.spec.ts`) covering frame stepping, drawing a box, moving an existing box, deleting a box, and seeking via a timestamped marker.
- Author `learn/07-vue-components-canvas-and-testing.md`.

## Non-goals

- Full review queue, rubric scoring form, and API persistence wiring inside `ClipDetailView.vue` (`M8`).

## Capabilities

### New Capabilities
- `clip-viewer-canvas`: Interactive Vue 3 ultrasound video scrubber, normalized `<canvas>` redaction box editor (draw, move, delete), and timestamped timeline markers.

### Modified Capabilities

## Impact

- `frontend/src/components/ClipViewer.vue`
- `frontend/src/__tests__/ClipViewer.spec.ts`
- `learn/07-vue-components-canvas-and-testing.md`
