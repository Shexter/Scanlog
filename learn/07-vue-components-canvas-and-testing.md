# Lesson 07: Custom Vue Components — Template Refs, `<canvas>` Normalization & Vitest

## 1. Concepts (Bridged from React `useRef`, Props/Callbacks & React Testing Library)

1. **Template `ref`s (`ref<HTMLCanvasElement | null>(null)`) vs React `useRef`**
   - In React, you pass `ref={canvasRef}` to JSX. In Vue 3, you declare `const canvasEl = ref<HTMLCanvasElement | null>(null)` (`frontend/src/components/ClipViewer.vue:47`) and write `ref="canvasEl"` (`string`, **not** `:ref="canvasEl"`) on `<canvas>` (`line 369`). Vue binds `canvasEl.value` to the DOM node right before `onMounted()`.
2. **`defineProps` + `defineEmits` + `v-model:boxes` vs React Callback Props**
   - In React, you pass `boxes={boxes} onBoxesChange={setBoxes}`.
   - In Vue 3, props flow **strictly one-way down** (`props.boxes` is readonly!), and upward changes use typed `defineEmits<{ "update:boxes": [boxes: EditableRedactionBox[]] }>()` (`ClipViewer.vue:38-42`). Naming the event `"update:boxes"` unlocks `<ClipViewer v-model:boxes="draftBoxes" />` in parent views!
3. **Imperative `<canvas>` Sync via `watch(..., { deep: true })` + Lifecycle Cleanup**
   - Because `<canvas>` is an imperative bitmap rather than declarative DOM, `watch(() => [props.boxes, ...], () => renderCanvas(), { deep: true })` (`ClipViewer.vue:168-174`) repaints whenever boxes, selection, or pointer drag coordinates change—and `onMounted` / `onUnmounted` (`lines 342-349`) pair `window.addEventListener("keydown", ...)` with `removeEventListener` (equivalent to `useEffect` cleanup).

---

## 2. Code Tour (`file:line`)

1. `frontend/src/components/ClipViewer.vue:1-16` — Separate `<script lang="ts">` block exports `EditableRedactionBox` and `TimelineMarker` interfaces cleanly alongside `<script setup lang="ts">`.
2. `frontend/src/components/ClipViewer.vue:87-96` — `normalizedPoint()` divides `(clientX - rect.left)` by `rect.width` and clamps to `[0, 1]`, keeping stored coordinates resolution-independent across mobile/desktop viewports.
3. `frontend/src/components/ClipViewer.vue:108-166` — `renderCanvas()` paints solid blackout vs translucent Reviewer outline inspection mode (`overlayStyle`) plus live cyan draft rectangles while dragging.
4. `frontend/src/components/ClipViewer.vue:176-265` — Pointer state machine (`idle` | `drawing` | `moving`) supporting draw-on-empty-space, hit-test drag-to-move (`findBoxAt`), and clamped `[0, 1 - width]` edge bounds.
5. `frontend/src/components/ClipViewer.vue:285-327` — Frame-accurate transport (`stepFrame(-1 | +1)`, `togglePlay`, `seekToMs`, and `selectTimelineMarker`).
6. `frontend/src/__tests__/ClipViewer.spec.ts:17-99` — Vitest + `@vue/test-utils` tests driving `pointerdown` → `pointermove` → `pointerup` and asserting emitted `update:boxes`, `timeChange`, and `selectMarker` payloads.

---

## 3. Trace an Interaction: Reviewer Draws & Moves a Redaction Box

Follow `frontend/src/__tests__/ClipViewer.spec.ts:39-83`:

1. Reviewer presses pointer at `(40, 10)` on a `200×100` `<canvas>`.
2. `onPointerDown` (`ClipViewer.vue:176`) calls `normalizedPoint()` → `{ nx: 0.2, ny: 0.1 }`, sees `findBoxAt()` return `-1`, and sets `interaction.value = { kind: "drawing", startX: 0.2, startY: 0.1, ... }`.
3. `onPointerMove` (`line 206`) updates `curX = 0.6, curY = 0.4`, triggering `watch` → `renderCanvas()` to draw a live preview box without mutating parent props yet.
4. `onPointerUp` (`line 228`) computes `{ x: 0.2, y: 0.1, width: 0.4, height: 0.3, source: "manual" }` and calls `emit("update:boxes", next)`.
5. When the Reviewer drags inside that box (`(60, 20)` → `(80, 25)`), `findBoxAt()` returns `0`, `interaction.value` switches to `kind: "moving"`, and `onPointerUp` emits `{ x: 0.3, y: 0.15, ... }`.

---

## 4. Why It's Built This Way

- **Pure Controlled Component (`props` down, `emit` up)**: `ClipViewer` knows nothing about `fetch` or Pinia—parent views decide *when* to persist edited boxes via `PUT /api/clips/<id>/redactions/`, making `ClipViewer` fast and deterministic to test in `jsdom`.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Test keyboard `Backspace` deletion
Add a test in `ClipViewer.spec.ts` selecting box `0` (`pointerdown` + `pointerup` inside box `0`) and dispatching `window.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace" }))`.

<details>
<summary>Solution</summary>

`handleKeyDown` (`ClipViewer.vue:275-283`) checks `props.editable && selectedIndex.value !== null`, ignores keystrokes inside `<input>`/`<textarea>`, and calls `deleteSelectedBox()`, emitting `update:boxes` with box `0` removed!
</details>

### Exercise 2: Spot why `await wrapper.setProps(...)` is `async` in Vue Test Utils
In `ClipViewer.spec.ts:66`, why must you `await wrapper.setProps({ boxes: firstEmit })` before triggering the next pointer event?

<details>
<summary>Solution</summary>

Vue batches reactive prop updates and `watch` callbacks onto the microtask queue (`nextTick()`). `await wrapper.setProps(...)` waits for Vue's scheduler to flush props and watchers before the next interaction runs.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why do we write `ref="canvasEl"` instead of `:ref="canvasEl"` on `<canvas>` in Vue `<template>`?**
<details>
<summary>Answer</summary>

`ref="canvasEl"` tells Vue's compiler to populate the `const canvasEl = ref(null)` binding in `<script setup>` with the DOM element. Writing `:ref="canvasEl"` (`v-bind:ref`) passes the value of `canvasEl` (`null`), unless passing a function `:ref="(el) => ..."`.
</details>

2. **Why shouldn't `ClipViewer` mutate `props.boxes.push(newBox)` directly inside `onPointerUp`?**
<details>
<summary>Answer</summary>

Vue enforces **one-way data flow**: mutating a parent's prop array inside a child desynchronizes parent state, triggers Vue warnings, and bypasses parent dirty-tracking (`hasUnsavedRedactionChanges`). Always emit `update:boxes` with a new array.
</details>

3. **Why does `watch()` on `[props.boxes, ...]` in `ClipViewer.vue:168-174` include `{ deep: true }`?**
<details>
<summary>Answer</summary>

Without `{ deep: true }`, a watcher on an array reference only fires when the outer array reference changes, missing nested coordinate updates if a caller mutates an inner object property.
</details>

4. **How does `ClipViewer` keep `<canvas>` boxes aligned with `<video>` across mobile and desktop screen sizes?**
<details>
<summary>Answer</summary>

Pointer coordinates are normalized via `getBoundingClientRect()` into `[0.0, 1.0]` ratios (`normalizedPoint`), and `renderCanvas()` multiplies `[0, 1]` ratios by `canvas.width` / `canvas.height` while CSS stretches both `<video>` and `<canvas>` identically over the `4:3` stage container.
</details>

5. **Why did `handleKeyDown` in `ClipViewer.vue:277-278` check `tag === "INPUT" || tag === "TEXTAREA"` before handling `Backspace`?**
<details>
<summary>Answer</summary>

Because `ClipViewer` shares the page with the Feedback Note `<textarea>` and Rubric comment inputs (`M8`)! Without that guard, pressing `Backspace` to fix a typo in a feedback comment while a redaction box happened to be selected would accidentally delete the redaction box!
</details>
