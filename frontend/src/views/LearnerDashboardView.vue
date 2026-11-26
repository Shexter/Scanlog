<script setup lang="ts">
import { onMounted, ref } from "vue";
import {
  api,
  ApiError,
  type Clip,
  type CredentialingProgressItem,
  type ScanType,
} from "@/api/client";

const progressItems = ref<CredentialingProgressItem[]>([]);
const scanTypes = ref<ScanType[]>([]);
const clips = ref<Clip[]>([]);
const loading = ref(true);
const loadError = ref<string | null>(null);

const selectedScanType = ref("");
const selectedFormat = ref<"mp4" | "dicom">("mp4");
const learnerNotes = ref("");
const selectedFile = ref<File | null>(null);
const uploading = ref(false);
const uploadError = ref<string | null>(null);

async function refreshDashboard(): Promise<void> {
  loading.value = true;
  loadError.value = null;
  try {
    const [prog, stRes, clipsRes] = await Promise.all([
      api.getCredentialingProgress(),
      api.listScanTypes(),
      api.listClips(),
    ]);
    progressItems.value = prog;
    scanTypes.value = stRes.results;
    clips.value = clipsRes.results;
    if (!selectedScanType.value && stRes.results[0]) {
      selectedScanType.value = stRes.results[0].id;
    }
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : "Failed to load logbook.";
  } finally {
    loading.value = false;
  }
}

function handleFileSelect(e: Event): void {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0] ?? null;
  selectedFile.value = file;
  if (file && file.name.toLowerCase().endsWith(".dcm")) {
    selectedFormat.value = "dicom";
  } else if (file) {
    selectedFormat.value = "mp4";
  }
}

async function handleUpload(): Promise<void> {
  if (!selectedScanType.value || !selectedFile.value) return;
  uploading.value = true;
  uploadError.value = null;
  try {
    const fd = new FormData();
    fd.append("scan_type", selectedScanType.value);
    fd.append("media_format", selectedFormat.value);
    fd.append("file", selectedFile.value);
    fd.append("learner_notes", learnerNotes.value);
    await api.uploadClip(fd);
    learnerNotes.value = "";
    selectedFile.value = null;
    await refreshDashboard();
  } catch (err) {
    uploadError.value = err instanceof ApiError ? err.message : "Upload failed.";
  } finally {
    uploading.value = false;
  }
}

function readTotalMs(clip: Clip): string {
  const timings = clip.pipeline_timings as Record<string, number> | null;
  if (timings && typeof timings.total_ms === "number") {
    return `${Math.round(timings.total_ms)} ms`;
  }
  return "—";
}

onMounted(() => {
  void refreshDashboard();
});
</script>

<template>
  <div class="dashboard-layout">
    <div class="header-row">
      <div>
        <h1>Learner POCUS Logbook</h1>
        <p class="lead">
          Track reviewed ultrasound scans toward illustrative program targets and upload new cine
          loops for de-identification and QA review.
        </p>
      </div>
      <a
        class="btn btn-primary"
        data-testid="export-pdf-btn"
        :href="api.logbookPdfUrl()"
        target="_blank"
        rel="noopener"
      >
        Export Logbook PDF
      </a>
    </div>

    <p v-if="loadError" class="error-banner" role="alert">{{ loadError }}</p>

    <div class="two-col">
      <section class="panel" aria-labelledby="progress-heading">
        <h2 id="progress-heading">Credentialing Progress</h2>
        <p class="disclaimer-line">
          Illustrative training example targets only — not official credentialing requirements.
        </p>

        <div v-if="loading" class="skeleton-stack" aria-busy="true">
          <div class="skeleton-row"></div>
          <div class="skeleton-row"></div>
        </div>

        <p v-else-if="progressItems.length === 0" class="empty-note">
          No active scan types configured yet. Ask a Program Director to seed scan types.
        </p>

        <ul v-else class="progress-list">
          <li v-for="item in progressItems" :key="item.scan_type_id" class="progress-item">
            <div class="progress-top">
              <span class="scan-name">{{ item.scan_type_name }}</span>
              <span class="tabular progress-counts">
                {{ item.confirmed_passing_count }} / {{ item.required_reviewed_scans }} passed
              </span>
            </div>
            <div
              class="progress-bar-track"
              role="progressbar"
              :aria-valuenow="item.progress_pct"
              aria-valuemin="0"
              aria-valuemax="100"
            >
              <div
                class="progress-bar-fill"
                :style="{ width: `${Math.min(100, item.progress_pct)}%` }"
              ></div>
            </div>
            <div class="progress-meta tabular">
              <span>Pending review / quarantine: {{ item.pending_count }}</span>
              <span>Needs work: {{ item.needs_work_count }}</span>
            </div>
          </li>
        </ul>
      </section>

      <section class="panel" aria-labelledby="upload-heading">
        <h2 id="upload-heading">Upload Ultrasound Clip</h2>
        <p class="section-sub">
          Clips remain quarantined until an assigned Reviewer confirms burned-in PHI redaction.
        </p>

        <form class="upload-form" @submit.prevent="handleUpload">
          <div class="field">
            <label for="upload-scan-type">Scan Type</label>
            <select
              id="upload-scan-type"
              v-model="selectedScanType"
              class="select"
              required
            >
              <option v-for="st in scanTypes" :key="st.id" :value="st.id">
                {{ st.name }}
              </option>
            </select>
          </div>

          <div class="field">
            <label for="upload-format">Media Format</label>
            <select id="upload-format" v-model="selectedFormat" class="select">
              <option value="mp4">MP4 Video (.mp4)</option>
              <option value="dicom">DICOM (.dcm)</option>
            </select>
          </div>

          <div class="field">
            <label for="upload-file">Clip File</label>
            <input
              id="upload-file"
              class="input"
              type="file"
              accept=".mp4,.dcm,video/mp4,application/dicom"
              required
              @change="handleFileSelect"
            />
          </div>

          <div class="field">
            <label for="upload-notes">Clinical View / Acquisition Notes</label>
            <textarea
              id="upload-notes"
              v-model="learnerNotes"
              class="textarea"
              rows="2"
              placeholder="e.g. Right upper quadrant hepatorenal view, curvilinear probe."
            />
          </div>

          <p v-if="uploadError" class="error-banner" role="alert">{{ uploadError }}</p>

          <button
            type="submit"
            class="btn btn-primary"
            :disabled="uploading || !selectedFile || !selectedScanType"
          >
            {{ uploading ? "Uploading & De-identifying..." : "Submit Clip to Quarantine" }}
          </button>
        </form>
      </section>
    </div>

    <section class="panel" aria-labelledby="clips-heading">
      <div class="table-header">
        <h2 id="clips-heading">Submitted Clips</h2>
        <button type="button" class="btn" @click="refreshDashboard">Refresh</button>
      </div>

      <p v-if="!loading && clips.length === 0" class="empty-note">
        No clips uploaded yet. Submit an MP4 or DICOM clip above to start the redaction pipeline.
      </p>

      <div v-else class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>Filename</th>
              <th>Scan Type</th>
              <th>Redaction</th>
              <th>Pipeline Stage</th>
              <th>Pipeline Time</th>
              <th>QA Verdict</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="clip in clips" :key="clip.id">
              <td>{{ clip.original_filename }}</td>
              <td>{{ clip.scan_type_name }}</td>
              <td>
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
              </td>
              <td>{{ clip.pipeline_status.replace(/_/g, " ") }}</td>
              <td class="tabular">{{ readTotalMs(clip) }}</td>
              <td class="tabular">
                <template v-if="clip.review">
                  {{ clip.review.average_score }} ·
                  {{ clip.review.is_passing ? "Passing" : "Needs work" }}
                </template>
                <span v-else class="muted-cell">Pending</span>
              </td>
              <td>
                <RouterLink :to="`/clips/${clip.id}`">Inspect</RouterLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dashboard-layout {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.header-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.header-row h1 {
  margin: 0 0 0.35rem;
  font-size: 1.5rem;
}

.lead {
  margin: 0;
  color: var(--text-secondary);
  max-width: 68ch;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
  gap: 1.5rem;
}

.panel h2 {
  margin: 0 0 0.35rem;
  font-size: 1.15rem;
}

.disclaimer-line,
.section-sub {
  margin: 0 0 1rem;
  font-size: 0.85rem;
  color: var(--text-muted);
}

.progress-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.progress-item {
  padding-bottom: 0.9rem;
  border-bottom: 1px solid var(--border-subtle);
}

.progress-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.progress-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 0.4rem;
  font-weight: 600;
}

.progress-counts {
  color: var(--text-secondary);
  font-size: 0.875rem;
}

.progress-bar-track {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-input);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
}

.progress-bar-fill {
  height: 100%;
  background: var(--accent-primary);
  transition: width 200ms ease-out;
}

.progress-meta {
  display: flex;
  justify-content: space-between;
  margin-top: 0.35rem;
  font-size: 0.8rem;
  color: var(--text-muted);
}

.upload-form {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.field label {
  font-size: 0.85rem;
  color: var(--text-secondary);
  font-weight: 500;
}

.table-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.85rem;
}

.table-scroll {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}

.data-table th,
.data-table td {
  text-align: left;
  padding: 0.65rem 0.75rem;
  border-bottom: 1px solid var(--border-subtle);
}

.data-table th {
  color: var(--text-secondary);
  font-weight: 600;
  font-size: 0.8125rem;
}

.muted-cell,
.empty-note {
  color: var(--text-muted);
}

.error-banner {
  margin: 0;
  padding: 0.6rem 0.8rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--status-danger);
  background: var(--status-danger-bg);
  color: var(--status-danger);
}

.skeleton-stack {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.skeleton-row {
  height: 44px;
  border-radius: var(--radius-sm);
  background: var(--bg-elevated);
}
</style>
