<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { storeToRefs } from "pinia";
import { useRoute } from "vue-router";
import {
  api,
  ApiError,
  type Clip,
  type ClipStreamUrls,
  type FeedbackNote,
  type RubricCriterion,
  type UserMe,
} from "@/api/client";
import ClipViewer, {
  type EditableRedactionBox,
  type TimelineMarker,
} from "@/components/ClipViewer.vue";
import { useAuthStore } from "@/stores/auth";

const route = useRoute();
const clipId = computed(() => String(route.params.id));

const authStore = useAuthStore();
const { isReviewer, isProgramDirector } = storeToRefs(authStore);
const canReview = computed(() => isReviewer.value || isProgramDirector.value);

const clip = ref<Clip | null>(null);
const streamUrls = ref<ClipStreamUrls | null>(null);
const rubricCriteria = ref<RubricCriterion[]>([]);
const notes = ref<FeedbackNote[]>([]);
const reviewers = ref<UserMe[]>([]);

const draftBoxes = ref<EditableRedactionBox[]>([]);
const boxesDirty = ref(false);
const currentMs = ref(0);

const scores = ref<Record<string, number>>({});
const overallComment = ref("");
const newNoteBody = ref("");
const replyDrafts = ref<Record<string, string>>({});
const reassignTarget = ref("");

const loading = ref(true);
const statusMessage = ref<string | null>(null);
const errorMessage = ref<string | null>(null);

const canEditRedaction = computed(
  () =>
    Boolean(clip.value) &&
    canReview.value &&
    (clip.value?.redaction_status === "quarantined" || isProgramDirector.value),
);

const activeVideoUrl = computed(() => {
  if (!streamUrls.value) return null;
  if (canEditRedaction.value && streamUrls.value.raw_source_url) {
    return streamUrls.value.raw_source_url;
  }
  return streamUrls.value.redacted_url;
});

const timelineMarkers = computed<TimelineMarker[]>(() =>
  notes.value.map((n) => ({
    id: n.id,
    timestamp_ms: n.timestamp_ms ?? 0,
    label: `${n.author_username}: ${n.body.slice(0, 42)}`,
  })),
);

async function loadWorkspace(): Promise<void> {
  loading.value = true;
  errorMessage.value = null;
  try {
    const fetchedClip = await api.getClip(clipId.value);
    clip.value = fetchedClip;
    draftBoxes.value = fetchedClip.redaction_boxes.map((b) => ({
      id: b.id,
      x: b.x,
      y: b.y,
      width: b.width,
      height: b.height,
      source: b.source,
    }));
    boxesDirty.value = false;
    reassignTarget.value = fetchedClip.assigned_reviewer ?? "";

    // Load stream URL if permitted (Quarantined learners receive 403 by design)
    try {
      streamUrls.value = await api.getClipStream(clipId.value);
    } catch {
      streamUrls.value = null;
    }

    const [stList, fetchedNotes] = await Promise.all([
      api.listScanTypes(),
      api.listFeedbackNotes(clipId.value),
    ]);
    notes.value = fetchedNotes;

    const matchingSt = stList.results.find((s) => s.id === fetchedClip.scan_type);
    const criteria = matchingSt?.rubric?.criteria ?? [];
    rubricCriteria.value = criteria;

    const existingScores = (fetchedClip.review?.scores ?? {}) as Record<string, number>;
    const nextScores: Record<string, number> = {};
    for (const c of criteria) {
      nextScores[c.slug] = existingScores[c.slug] ?? 4;
    }
    scores.value = nextScores;
    overallComment.value = fetchedClip.review?.overall_comment ?? "";

    if (isProgramDirector.value) {
      const revList = await api.listUsers("reviewer");
      reviewers.value = revList.results;
    }
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Failed to load clip.";
  } finally {
    loading.value = false;
  }
}

function onBoxesUpdate(updated: EditableRedactionBox[]): void {
  draftBoxes.value = updated;
  boxesDirty.value = true;
}

async function saveRedactions(): Promise<void> {
  if (!clip.value) return;
  statusMessage.value = null;
  errorMessage.value = null;
  try {
    await api.updateRedactions(clip.value.id, draftBoxes.value);
    statusMessage.value = "Redaction boxes saved and redacted MP4 re-rendered.";
    await loadWorkspace();
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Failed to save boxes.";
  }
}

async function handleConfirmRedaction(): Promise<void> {
  if (!clip.value) return;
  statusMessage.value = null;
  errorMessage.value = null;
  try {
    if (boxesDirty.value) {
      await api.updateRedactions(clip.value.id, draftBoxes.value);
    }
    await api.confirmRedaction(clip.value.id);
    statusMessage.value = "Redaction confirmed. Clip released from quarantine.";
    await loadWorkspace();
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Failed to confirm redaction.";
  }
}

async function handleSubmitReview(): Promise<void> {
  if (!clip.value) return;
  statusMessage.value = null;
  errorMessage.value = null;
  try {
    await api.submitReview(clip.value.id, {
      scores: scores.value,
      overall_comment: overallComment.value,
    });
    statusMessage.value = "Rubric review submitted.";
    await loadWorkspace();
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Failed to submit review.";
  }
}

async function handleAddNote(parentId: string | null = null): Promise<void> {
  if (!clip.value) return;
  const body = parentId ? (replyDrafts.value[parentId] ?? "").trim() : newNoteBody.value.trim();
  if (!body) return;

  try {
    await api.createFeedbackNote(clip.value.id, {
      timestamp_ms: currentMs.value,
      body,
      parent: parentId,
    });
    if (parentId) {
      replyDrafts.value[parentId] = "";
    } else {
      newNoteBody.value = "";
    }
    notes.value = await api.listFeedbackNotes(clip.value.id);
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Could not post note.";
  }
}

async function handleReassign(): Promise<void> {
  if (!clip.value || !reassignTarget.value) return;
  try {
    await api.reassignClip(clip.value.id, reassignTarget.value);
    statusMessage.value = "Reviewer reassigned.";
    await loadWorkspace();
  } catch (err) {
    errorMessage.value = err instanceof ApiError ? err.message : "Reassignment failed.";
  }
}

onMounted(() => {
  void loadWorkspace();
});
</script>

<template>
  <div v-if="loading" class="panel" aria-busy="true">Loading clip workbench...</div>
  <div v-else-if="!clip" class="panel" role="alert">
    {{ errorMessage ?? "Clip not found." }}
  </div>

  <div v-else class="workbench-grid">
    <div class="left-stage">
      <div class="clip-header">
        <div>
          <h1>{{ clip.original_filename }}</h1>
          <p class="meta-line tabular">
            {{ clip.scan_type_name }} · Learner: {{ clip.learner_username }} ·
            <span
              class="badge"
              :class="
                clip.redaction_status === 'confirmed'
                  ? 'badge-confirmed'
                  : 'badge-quarantine'
              "
            >
              {{ clip.redaction_status }}
            </span>
          </p>
        </div>

        <div v-if="canEditRedaction" class="redaction-actions">
          <button
            type="button"
            class="btn"
            :disabled="!boxesDirty"
            @click="saveRedactions"
          >
            Save Boxes ({{ draftBoxes.length }})
          </button>
          <button
            v-if="clip.redaction_status === 'quarantined'"
            type="button"
            class="btn btn-primary"
            data-testid="confirm-redaction-btn"
            @click="handleConfirmRedaction"
          >
            Confirm Redaction
          </button>
        </div>
      </div>

      <p v-if="statusMessage" class="ok-banner" role="status">{{ statusMessage }}</p>
      <p v-if="errorMessage" class="error-banner" role="alert">{{ errorMessage }}</p>

      <ClipViewer
        :video-url="activeVideoUrl"
        :boxes="draftBoxes"
        :editable="canEditRedaction"
        :duration-ms="clip.duration_ms || 3000"
        :frame-count="clip.frame_count || 45"
        :markers="timelineMarkers"
        @update:boxes="onBoxesUpdate"
        @time-change="currentMs = $event"
      />

      <section class="panel telemetry-bar">
        <h2>De-identification Pipeline Telemetry</h2>
        <div class="telemetry-row tabular">
          <span>Stage: {{ clip.pipeline_status.replace(/_/g, " ") }}</span>
          <span>DICOM Scrubbed: {{ clip.dicom_tags_scrubbed ? "Yes" : "N/A" }}</span>
          <span>Boxes: {{ draftBoxes.length }}</span>
          <span>
            Timings:
            {{ JSON.stringify(clip.pipeline_timings ?? {}) }}
          </span>
        </div>
        <p v-if="clip.pipeline_error" class="error-banner">{{ clip.pipeline_error }}</p>
        <p v-if="clip.residual_text_detected" class="error-banner" role="alert">
          Post-redaction OCR still reads text in the burned output. Check every frame for PHI
          before confirming.
        </p>
      </section>
    </div>

    <aside class="right-rail">
      <section v-if="isProgramDirector" class="panel">
        <h2>Reviewer Assignment</h2>
        <div class="inline-row">
          <select v-model="reassignTarget" class="select" aria-label="Assigned Reviewer">
            <option value="">Unassigned</option>
            <option v-for="rev in reviewers" :key="rev.id" :value="rev.id">
              {{ rev.username }}
            </option>
          </select>
          <button type="button" class="btn" @click="handleReassign">Reassign</button>
        </div>
      </section>

      <section class="panel">
        <h2>Rubric Evaluation</h2>
        <template v-if="canReview && rubricCriteria.length > 0">
          <form class="rubric-form" @submit.prevent="handleSubmitReview">
            <div v-for="crit in rubricCriteria" :key="crit.id" class="criterion-row">
              <label :for="`crit-${crit.slug}`">{{ crit.label }}</label>
              <select
                :id="`crit-${crit.slug}`"
                v-model.number="scores[crit.slug]"
                class="select score-select tabular"
              >
                <option :value="1">1 — Non-diagnostic</option>
                <option :value="2">2 — Suboptimal</option>
                <option :value="3">3 — Adequate</option>
                <option :value="4">4 — Good</option>
                <option :value="5">5 — Exemplary</option>
              </select>
            </div>

            <div class="criterion-row">
              <label for="overall-comment">Overall QA Summary</label>
              <textarea
                id="overall-comment"
                v-model="overallComment"
                class="textarea"
                rows="2"
              />
            </div>

            <button type="submit" class="btn btn-primary" data-testid="submit-review-btn">
              Submit Rubric Score
            </button>
          </form>
        </template>

        <div v-else-if="clip.review" class="review-summary tabular">
          <p>
            <strong>Average Score:</strong> {{ clip.review.average_score }} / 5.00 ·
            <strong>{{ clip.review.is_passing ? "Passing" : "Needs Work" }}</strong>
          </p>
          <p v-if="clip.review.overall_comment">{{ clip.review.overall_comment }}</p>
        </div>

        <p v-else class="muted-note">Awaiting Reviewer rubric evaluation.</p>
      </section>

      <section class="panel">
        <h2>Timestamped Feedback</h2>
        <form
          v-if="canReview || clip.redaction_status === 'confirmed'"
          class="note-form"
          @submit.prevent="handleAddNote(null)"
        >
          <label for="new-note" class="tabular">
            Pin comment at {{ currentMs }} ms:
          </label>
          <textarea
            id="new-note"
            v-model="newNoteBody"
            class="textarea"
            rows="2"
            placeholder="Describe probe angle, gain, depth, or anatomy..."
          />
          <button type="submit" class="btn">Post Timestamped Note</button>
        </form>

        <ul v-if="notes.length > 0" class="notes-list">
          <li v-for="note in notes" :key="note.id" class="note-item">
            <div class="note-meta tabular">
              <strong>{{ note.author_username }}</strong> · @{{ note.timestamp_ms }}ms
            </div>
            <p class="note-body">{{ note.body }}</p>

            <ul v-if="note.replies.length > 0" class="reply-list">
              <li v-for="rep in note.replies" :key="rep.id">
                <strong>{{ rep.author_username }}:</strong> {{ rep.body }}
              </li>
            </ul>

            <div
              v-if="canReview || clip.redaction_status === 'confirmed'"
              class="inline-row reply-box"
            >
              <input
                v-model="replyDrafts[note.id]"
                class="input"
                type="text"
                :aria-label="`Reply to ${note.author_username}`"
                placeholder="Reply..."
              />
              <button type="button" class="btn" @click="handleAddNote(note.id)">
                Reply
              </button>
            </div>
          </li>
        </ul>
        <p v-else class="muted-note">No timestamped feedback notes yet.</p>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.workbench-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(320px, 1fr);
  gap: 1.5rem;
}

@media (max-width: 960px) {
  .workbench-grid {
    grid-template-columns: 1fr;
  }
}

.left-stage,
.right-rail {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.clip-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.clip-header h1 {
  margin: 0 0 0.25rem;
  font-size: 1.35rem;
}

.meta-line {
  margin: 0;
  color: var(--text-secondary);
  font-size: 0.875rem;
}

.redaction-actions,
.inline-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.panel h2 {
  margin: 0 0 0.75rem;
  font-size: 1.05rem;
}

.telemetry-row {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  font-size: 0.82rem;
  color: var(--text-secondary);
}

.rubric-form,
.note-form {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.criterion-row {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.criterion-row label,
.note-form label {
  font-size: 0.85rem;
  color: var(--text-secondary);
}

.notes-list,
.reply-list {
  list-style: none;
  padding: 0;
  margin: 0.85rem 0 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.note-item {
  padding-top: 0.75rem;
  border-top: 1px solid var(--border-subtle);
}

.note-meta {
  font-size: 0.8rem;
  color: var(--accent-primary);
}

.note-body {
  margin: 0.25rem 0 0.5rem;
}

.reply-list {
  margin-top: 0.35rem;
  padding-left: 0.85rem;
  font-size: 0.85rem;
  color: var(--text-secondary);
}

.reply-box {
  margin-top: 0.5rem;
}

.muted-note {
  color: var(--text-muted);
  margin: 0.5rem 0 0;
}

.ok-banner {
  margin: 0;
  padding: 0.6rem 0.8rem;
  border-radius: var(--radius-sm);
  border: 1px solid rgba(16, 185, 129, 0.5);
  background: var(--status-confirmed-bg);
  color: #34d399;
}

.error-banner {
  margin: 0;
  padding: 0.6rem 0.8rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--status-danger);
  background: var(--status-danger-bg);
  color: var(--status-danger);
}
</style>
