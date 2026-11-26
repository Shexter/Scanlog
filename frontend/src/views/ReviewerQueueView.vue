<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { api, ApiError, type Clip } from "@/api/client";

const clips = ref<Clip[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const activeFilter = ref<"quarantined" | "unscored" | "all">("quarantined");

const filteredClips = computed(() => {
  if (activeFilter.value === "quarantined") {
    return clips.value.filter((c) => c.redaction_status === "quarantined");
  }
  if (activeFilter.value === "unscored") {
    return clips.value.filter((c) => c.redaction_status === "confirmed" && !c.review);
  }
  return clips.value;
});

async function loadQueue(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const res = await api.listClips();
    clips.value = res.results;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Unable to load review queue.";
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadQueue();
});
</script>

<template>
  <div class="queue-layout">
    <div class="queue-header">
      <div>
        <h1>Reviewer QA Queue</h1>
        <p class="lead">
          Confirm burned-in PHI redactions to unlock quarantined clips, then score image
          acquisition and interpretation against the scan-type rubric.
        </p>
      </div>
      <button type="button" class="btn" @click="loadQueue">Refresh Queue</button>
    </div>

    <div class="filter-bar" role="tablist" aria-label="Queue filter">
      <button
        type="button"
        class="btn"
        :class="{ 'btn-primary': activeFilter === 'quarantined' }"
        @click="activeFilter = 'quarantined'"
      >
        Quarantined ({{ clips.filter((c) => c.redaction_status === "quarantined").length }})
      </button>
      <button
        type="button"
        class="btn"
        :class="{ 'btn-primary': activeFilter === 'unscored' }"
        @click="activeFilter = 'unscored'"
      >
        Ready to Score ({{
          clips.filter((c) => c.redaction_status === "confirmed" && !c.review).length
        }})
      </button>
      <button
        type="button"
        class="btn"
        :class="{ 'btn-primary': activeFilter === 'all' }"
        @click="activeFilter = 'all'"
      >
        All Assigned ({{ clips.length }})
      </button>
    </div>

    <p v-if="error" class="error-banner" role="alert">{{ error }}</p>

    <section class="panel">
      <p v-if="!loading && filteredClips.length === 0" class="empty-note">
        No assigned clips in this queue bucket.
      </p>

      <div v-else class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>Learner</th>
              <th>Scan Type</th>
              <th>Filename</th>
              <th>Redaction</th>
              <th>Boxes</th>
              <th>Rubric Score</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="clip in filteredClips" :key="clip.id">
              <td>{{ clip.learner_username }}</td>
              <td>{{ clip.scan_type_name }}</td>
              <td>{{ clip.original_filename }}</td>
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
              <td class="tabular">{{ clip.redaction_boxes.length }}</td>
              <td class="tabular">
                <template v-if="clip.review">
                  {{ clip.review.average_score }} ({{
                    clip.review.is_passing ? "Pass" : "Needs work"
                  }})
                </template>
                <span v-else class="empty-note">Unscored</span>
              </td>
              <td>
                <RouterLink class="btn btn-primary" :to="`/clips/${clip.id}`">
                  Open QA Workbench
                </RouterLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.queue-layout {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.queue-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.queue-header h1 {
  margin: 0 0 0.35rem;
  font-size: 1.5rem;
}

.lead {
  margin: 0;
  color: var(--text-secondary);
  max-width: 68ch;
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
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
  font-size: 0.8125rem;
}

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
</style>
