<script lang="ts">
export interface EditableRedactionBox {
  id?: string;
  x: number;
  y: number;
  width: number;
  height: number;
  source?: "ocr" | "manual";
}

export interface TimelineMarker {
  id: string;
  timestamp_ms: number;
  label: string;
}
</script>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    videoUrl: string | null;
    boxes: EditableRedactionBox[];
    editable?: boolean;
    durationMs?: number;
    frameCount?: number;
    markers?: TimelineMarker[];
  }>(),
  {
    editable: false,
    durationMs: 3000,
    frameCount: 45,
    markers: () => [],
  },
);

const emit = defineEmits<{
  "update:boxes": [boxes: EditableRedactionBox[]];
  timeChange: [timestampMs: number];
  selectMarker: [markerId: string, timestampMs: number];
}>();

// LEARN: In Vue 3, a ref<HTMLVideoElement | null>(null) whose variable name matches
// ref="videoEl" in <template> binds the real DOM element on mount (like React useRef).
const videoEl = ref<HTMLVideoElement | null>(null);
const canvasEl = ref<HTMLCanvasElement | null>(null);

const isPlaying = ref(false);
const currentMs = ref(0);
const selectedIndex = ref<number | null>(null);
const overlayStyle = ref<"blackout" | "outline">("outline");

type InteractionMode =
  | { kind: "idle" }
  | { kind: "drawing"; startX: number; startY: number; curX: number; curY: number }
  | {
      kind: "moving";
      index: number;
      startClientX: number;
      startClientY: number;
      origX: number;
      origY: number;
      curX: number;
      curY: number;
    };

const interaction = ref<InteractionMode>({ kind: "idle" });

const effectiveDurationMs = computed(() => Math.max(100, props.durationMs || 3000));
const effectiveFrameCount = computed(() => Math.max(1, props.frameCount || 30));
const frameStepMs = computed(() =>
  Math.max(10, Math.round(effectiveDurationMs.value / effectiveFrameCount.value)),
);
const currentFrameNumber = computed(() =>
  Math.min(
    effectiveFrameCount.value,
    Math.floor(currentMs.value / frameStepMs.value) + 1,
  ),
);

function clamp(val: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, val));
}

function round4(val: number): number {
  return Math.round(val * 10000) / 10000;
}

function normalizedPoint(e: PointerEvent): { nx: number; ny: number } | null {
  const canvas = canvasEl.value;
  if (!canvas) return null;
  const rect = canvas.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return null;
  return {
    nx: clamp((e.clientX - rect.left) / rect.width, 0, 1),
    ny: clamp((e.clientY - rect.top) / rect.height, 0, 1),
  };
}

const snapshotBoxes = [...props.boxes];

function findBoxAt(nx: number, ny: number): number {
  for (let i = snapshotBoxes.length - 1; i >= 0; i -= 1) {
    const b = snapshotBoxes[i]!;
    if (nx >= b.x && nx <= b.x + b.width && ny >= b.y && ny <= b.y + b.height) {
      return i;
    }
  }
  return -1;
}

function renderCanvas(): void {
  const canvas = canvasEl.value;
  if (!canvas) return;
  let ctx: CanvasRenderingContext2D | null = null;
  try {
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!ctx) return;

  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const activeBoxes = props.boxes.map((b, idx) => {
    if (interaction.value.kind === "moving" && interaction.value.index === idx) {
      return { ...b, x: interaction.value.curX, y: interaction.value.curY };
    }
    return b;
  });

  activeBoxes.forEach((box, idx) => {
    const rx = box.x * w;
    const ry = box.y * h;
    const rw = box.width * w;
    const rh = box.height * h;

    if (!props.editable || overlayStyle.value === "blackout") {
      ctx.fillStyle = "#000000";
      ctx.fillRect(rx, ry, rw, rh);
    } else {
      ctx.fillStyle = "rgba(0, 0, 0, 0.58)";
      ctx.fillRect(rx, ry, rw, rh);
    }

    if (props.editable) {
      const isSelected = selectedIndex.value === idx;
      ctx.strokeStyle = isSelected ? "#2dd4bf" : "#f59e0b";
      ctx.lineWidth = isSelected ? 2.5 : 1.5;
      ctx.strokeRect(rx, ry, rw, rh);
    }
  });

  if (interaction.value.kind === "drawing") {
    const x1 = Math.min(interaction.value.startX, interaction.value.curX) * w;
    const y1 = Math.min(interaction.value.startY, interaction.value.curY) * h;
    const rw = Math.abs(interaction.value.curX - interaction.value.startX) * w;
    const rh = Math.abs(interaction.value.curY - interaction.value.startY) * h;
    ctx.fillStyle = "rgba(45, 212, 191, 0.22)";
    ctx.fillRect(x1, y1, rw, rh);
    ctx.strokeStyle = "#2dd4bf";
    ctx.lineWidth = 2;
    ctx.strokeRect(x1, y1, rw, rh);
  }
}

watch(
  () => [props.boxes, props.editable, selectedIndex.value, overlayStyle.value, interaction.value],
  () => {
    renderCanvas();
  },
  { deep: true },
);

function onPointerDown(e: PointerEvent): void {
  if (!props.editable) return;
  const pt = normalizedPoint(e);
  if (!pt) return;

  const hitIdx = findBoxAt(pt.nx, pt.ny);
  if (hitIdx >= 0) {
    const hit = props.boxes[hitIdx]!;
    selectedIndex.value = hitIdx;
    interaction.value = {
      kind: "moving",
      index: hitIdx,
      startClientX: pt.nx,
      startClientY: pt.ny,
      origX: hit.x,
      origY: hit.y,
      curX: hit.x,
      curY: hit.y,
    };
    return;
  }

  selectedIndex.value = null;
  interaction.value = {
    kind: "drawing",
    startX: pt.nx,
    startY: pt.ny,
    curX: pt.nx,
    curY: pt.ny,
  };
}

function onPointerMove(e: PointerEvent): void {
  if (!props.editable || interaction.value.kind === "idle") return;
  const pt = normalizedPoint(e);
  if (!pt) return;

  if (interaction.value.kind === "drawing") {
    interaction.value = { ...interaction.value, curX: pt.nx, curY: pt.ny };
  } else if (interaction.value.kind === "moving") {
    const box = props.boxes[interaction.value.index];
    if (!box) return;
    const dx = pt.nx - interaction.value.startClientX;
    const dy = pt.ny - interaction.value.startClientY;
    interaction.value = {
      ...interaction.value,
      curX: clamp(interaction.value.origX + dx, 0, 1 - box.width),
      curY: clamp(interaction.value.origY + dy, 0, 1 - box.height),
    };
  }
}

function onPointerUp(e: PointerEvent): void {
  if (!props.editable || interaction.value.kind === "idle") return;
  const pt = normalizedPoint(e);
  const state = interaction.value;
  interaction.value = { kind: "idle" };

  if (state.kind === "drawing") {
    const endX = pt ? pt.nx : state.curX;
    const endY = pt ? pt.ny : state.curY;
    const x = round4(Math.min(state.startX, endX));
    const y = round4(Math.min(state.startY, endY));
    const width = round4(Math.abs(endX - state.startX));
    const height = round4(Math.abs(endY - state.startY));
    if (width >= 0.01 && height >= 0.01) {
      const next: EditableRedactionBox[] = [
        ...props.boxes,
        { x, y, width, height, source: "manual" },
      ];
      selectedIndex.value = next.length - 1;
      emit("update:boxes", next);
    }
    return;
  }

  if (state.kind === "moving") {
    const box = props.boxes[state.index];
    if (!box) return;
    const endX = pt ? pt.nx : state.startClientX;
    const endY = pt ? pt.ny : state.startClientY;
    const nextX = round4(clamp(state.origX + (endX - state.startClientX), 0, 1 - box.width));
    const nextY = round4(clamp(state.origY + (endY - state.startClientY), 0, 1 - box.height));
    if (nextX !== box.x || nextY !== box.y) {
      const next = props.boxes.map((b, i) =>
        i === state.index ? { ...b, x: nextX, y: nextY } : b,
      );
      emit("update:boxes", next);
    }
  }
}

function deleteSelectedBox(): void {
  if (!props.editable || selectedIndex.value === null) return;
  const idx = selectedIndex.value;
  selectedIndex.value = null;
  emit(
    "update:boxes",
    props.boxes.filter((_, i) => i !== idx),
  );
}

function handleKeyDown(e: KeyboardEvent): void {
  if (!props.editable || selectedIndex.value === null) return;
  const tag = (e.target as HTMLElement | null)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA") return;
  if (e.key === "Delete" || e.key === "Backspace") {
    e.preventDefault();
    deleteSelectedBox();
  }
}

function seekToMs(ms: number): void {
  const target = clamp(Math.round(ms), 0, effectiveDurationMs.value);
  currentMs.value = target;
  if (videoEl.value) {
    videoEl.value.currentTime = target / 1000;
  }
  emit("timeChange", target);
}

function stepFrame(delta: number): void {
  if (videoEl.value && !videoEl.value.paused) {
    videoEl.value.pause();
    isPlaying.value = false;
  }
  seekToMs(currentMs.value + delta * frameStepMs.value);
}

async function togglePlay(): Promise<void> {
  const vid = videoEl.value;
  if (!vid) return;
  if (vid.paused) {
    try {
      await vid.play();
      isPlaying.value = true;
    } catch {
      isPlaying.value = false;
    }
  } else {
    vid.pause();
    isPlaying.value = false;
  }
}

function onVideoTimeUpdate(): void {
  if (!videoEl.value) return;
  const ms = Math.round(videoEl.value.currentTime * 1000);
  currentMs.value = ms;
  emit("timeChange", ms);
}

function selectTimelineMarker(marker: TimelineMarker): void {
  seekToMs(marker.timestamp_ms);
  emit("selectMarker", marker.id, marker.timestamp_ms);
}

function formatMs(ms: number): string {
  const totalSec = Math.floor(ms / 1000);
  const remMs = ms % 1000;
  const mins = String(Math.floor(totalSec / 60)).padStart(2, "0");
  const secs = String(totalSec % 60).padStart(2, "0");
  const millis = String(remMs).padStart(3, "0");
  return `${mins}:${secs}.${millis}`;
}

onMounted(() => {
  window.addEventListener("keydown", handleKeyDown);
  renderCanvas();
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeyDown);
});
</script>

<template>
  <div class="viewer-root">
    <div class="stage-frame">
      <video
        v-if="videoUrl"
        ref="videoEl"
        class="cine-video"
        :src="videoUrl"
        playsinline
        @timeupdate="onVideoTimeUpdate"
        @ended="isPlaying = false"
      />
      <div v-else class="quarantine-placeholder">
        <p>Video playback locked while clip is in quarantine.</p>
      </div>

      <canvas
        ref="canvasEl"
        data-testid="redaction-canvas"
        class="overlay-canvas"
        :class="{ editable }"
        width="640"
        height="480"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
      />
    </div>

    <div class="scrubber-bar">
      <div class="transport-row">
        <div class="transport-buttons">
          <button
            type="button"
            class="btn"
            data-testid="step-prev"
            aria-label="Previous frame"
            @click="stepFrame(-1)"
          >
            -1f
          </button>
          <button
            type="button"
            class="btn btn-primary"
            data-testid="play-toggle"
            @click="togglePlay"
          >
            {{ isPlaying ? "Pause" : "Play" }}
          </button>
          <button
            type="button"
            class="btn"
            data-testid="step-next"
            aria-label="Next frame"
            @click="stepFrame(1)"
          >
            +1f
          </button>
        </div>

        <div class="time-readout tabular">
          Frame {{ currentFrameNumber }} / {{ effectiveFrameCount }} ·
          {{ formatMs(currentMs) }} / {{ formatMs(effectiveDurationMs) }}
        </div>

        <div v-if="editable" class="editor-controls">
          <button
            type="button"
            class="btn"
            @click="overlayStyle = overlayStyle === 'outline' ? 'blackout' : 'outline'"
          >
            {{ overlayStyle === "outline" ? "Preview Solid Blackout" : "Edit Outlines" }}
          </button>
          <button
            type="button"
            class="btn btn-danger"
            data-testid="delete-selected-box"
            :disabled="selectedIndex === null"
            @click="deleteSelectedBox"
          >
            Delete Selected Box
          </button>
        </div>
      </div>

      <div class="timeline-track">
        <input
          type="range"
          class="timeline-range"
          aria-label="Clip timeline scrubber"
          min="0"
          :max="effectiveDurationMs"
          :value="currentMs"
          @input="seekToMs(Number(($event.target as HTMLInputElement).value))"
        />

        <div v-if="markers.length > 0" class="marker-rail" aria-label="Timestamped feedback pins">
          <button
            v-for="marker in markers"
            :key="marker.id"
            type="button"
            class="marker-pin tabular"
            :data-testid="`marker-${marker.id}`"
            :style="{
              left: `${clamp((marker.timestamp_ms / effectiveDurationMs) * 100, 0, 100)}%`,
            }"
            :title="`${formatMs(marker.timestamp_ms)} — ${marker.label}`"
            @click="selectTimelineMarker(marker)"
          >
            {{ formatMs(marker.timestamp_ms) }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.viewer-root {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.stage-frame {
  position: relative;
  width: 100%;
  aspect-ratio: 4 / 3;
  background: #05080c;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  overflow: hidden;
}

.cine-video {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: fill;
}

.quarantine-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1.5rem;
  color: var(--text-secondary);
  text-align: center;
}

.overlay-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  touch-action: none;
}

.overlay-canvas.editable {
  cursor: crosshair;
}

.scrubber-bar {
  background: var(--bg-panel);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  padding: 0.85rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.transport-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.transport-buttons,
.editor-controls {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.time-readout {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  color: var(--text-secondary);
}

.timeline-track {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.timeline-range {
  width: 100%;
  accent-color: var(--accent-primary);
  cursor: pointer;
}

.marker-rail {
  position: relative;
  min-height: 1.6rem;
}

.marker-pin {
  position: absolute;
  transform: translateX(-50%);
  padding: 0.1rem 0.45rem;
  font-size: 0.72rem;
  font-family: var(--font-mono);
  border-radius: 999px;
  border: 1px solid var(--accent-primary);
  background: var(--bg-elevated);
  color: var(--accent-primary);
  cursor: pointer;
}

.marker-pin:hover {
  background: var(--accent-primary);
  color: var(--accent-ink);
}
</style>
