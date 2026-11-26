<script setup lang="ts">
import { onMounted, ref } from "vue";
import {
  api,
  ApiError,
  type AuditEvent,
  type Cohort,
  type ScanType,
} from "@/api/client";

const scanTypes = ref<ScanType[]>([]);
const thresholdDrafts = ref<Record<string, number>>({});
const cohorts = ref<Cohort[]>([]);
const auditEvents = ref<AuditEvent[]>([]);

const searchQuery = ref("");
const actionFilter = ref("");
const statusMsg = ref<string | null>(null);
const errorMsg = ref<string | null>(null);

async function loadConsole(): Promise<void> {
  errorMsg.value = null;
  try {
    const [stRes, cohRes] = await Promise.all([api.listScanTypes(), api.listCohorts()]);
    scanTypes.value = stRes.results;
    cohorts.value = cohRes.results;
    for (const st of stRes.results) {
      thresholdDrafts.value[st.id] = st.threshold?.required_reviewed_scans ?? 25;
    }
    await fetchAuditLog();
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : "Failed to load director console.";
  }
}

async function fetchAuditLog(): Promise<void> {
  const params = new URLSearchParams();
  if (searchQuery.value.trim()) params.set("search", searchQuery.value.trim());
  if (actionFilter.value) params.set("action", actionFilter.value);
  const res = await api.listAuditEvents(params.toString());
  auditEvents.value = res.results;
}

async function saveThreshold(st: ScanType): Promise<void> {
  statusMsg.value = null;
  errorMsg.value = null;
  try {
    const count = Number(thresholdDrafts.value[st.id] ?? 25);
    await api.updateScanType(st.id, {
      threshold: {
        required_reviewed_scans: count,
        is_illustrative_example: true,
      },
    });
    statusMsg.value = `Updated illustrative threshold for ${st.name} to ${count} scans.`;
    await fetchAuditLog();
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : "Could not update threshold.";
  }
}

onMounted(() => {
  void loadConsole();
});
</script>

<template>
  <div class="console-layout">
    <div>
      <h1>Program Director Console</h1>
      <p class="lead">
        Configure illustrative credentialing targets per scan type, inspect training cohorts, and
        query the append-only security and QA audit log.
      </p>
    </div>

    <p v-if="statusMsg" class="ok-banner" role="status">{{ statusMsg }}</p>
    <p v-if="errorMsg" class="error-banner" role="alert">{{ errorMsg }}</p>

    <div class="two-col">
      <section class="panel" aria-labelledby="thresholds-heading">
        <h2 id="thresholds-heading">Scan-Type Credentialing Thresholds (Examples)</h2>
        <table class="data-table">
          <thead>
            <tr>
              <th>Scan Type</th>
              <th>Example Target</th>
              <th>Save</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="st in scanTypes" :key="st.id">
              <td>{{ st.name }}</td>
              <td>
                <input
                  v-model.number="thresholdDrafts[st.id]"
                  type="number"
                  min="1"
                  max="500"
                  class="input compact-input tabular"
                  :aria-label="`Target scans for ${st.name}`"
                />
              </td>
              <td>
                <button type="button" class="btn" @click="saveThreshold(st)">
                  Update
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="panel" aria-labelledby="cohorts-heading">
        <h2 id="cohorts-heading">Active Training Cohorts</h2>
        <p v-if="cohorts.length === 0" class="muted-note">No cohorts created yet.</p>
        <table v-else class="data-table">
          <thead>
            <tr>
              <th>Cohort</th>
              <th>Learners</th>
              <th>Reviewers</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="coh in cohorts" :key="coh.id">
              <td>{{ coh.name }}</td>
              <td class="tabular">{{ coh.learners?.length ?? 0 }}</td>
              <td class="tabular">{{ coh.reviewers?.length ?? 0 }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>

    <section class="panel" aria-labelledby="audit-heading">
      <div class="audit-toolbar">
        <h2 id="audit-heading">Append-Only Audit Log</h2>
        <form class="audit-filters" @submit.prevent="fetchAuditLog">
          <input
            v-model="searchQuery"
            class="input"
            type="search"
            aria-label="Search audit events"
            placeholder="Search actor or target UUID..."
          />
          <select v-model="actionFilter" class="select" aria-label="Filter by action">
            <option value="">All Actions</option>
            <option value="clip.uploaded">clip.uploaded</option>
            <option value="clip.viewed">clip.viewed</option>
            <option value="redaction.updated">redaction.updated</option>
            <option value="redaction.confirmed">redaction.confirmed</option>
            <option value="review.submitted">review.submitted</option>
            <option value="clip.reassigned">clip.reassigned</option>
            <option value="logbook.exported">logbook.exported</option>
            <option value="threshold.updated">threshold.updated</option>
            <option value="user.authenticated">user.authenticated</option>
          </select>
          <button type="submit" class="btn btn-primary">Search</button>
        </form>
      </div>

      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Target</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="ev in auditEvents" :key="ev.id">
              <td class="tabular">{{ ev.created_at }}</td>
              <td>{{ ev.actor_username ?? "system" }}</td>
              <td class="tabular">{{ ev.action }}</td>
              <td class="tabular">{{ ev.target_type }}:{{ ev.target_id }}</td>
              <td class="tabular">{{ ev.ip_address ?? "—" }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.console-layout {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.console-layout h1 {
  margin: 0 0 0.35rem;
  font-size: 1.5rem;
}

.lead {
  margin: 0;
  color: var(--text-secondary);
  max-width: 70ch;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
  gap: 1.5rem;
}

.panel h2 {
  margin: 0 0 0.85rem;
  font-size: 1.1rem;
}

.compact-input {
  max-width: 96px;
}

.audit-toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  margin-bottom: 0.85rem;
}

.audit-toolbar h2 {
  margin: 0;
}

.audit-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.audit-filters .input,
.audit-filters .select {
  width: auto;
  min-width: 190px;
}

.table-scroll {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.88rem;
}

.data-table th,
.data-table td {
  text-align: left;
  padding: 0.6rem 0.7rem;
  border-bottom: 1px solid var(--border-subtle);
}

.data-table th {
  color: var(--text-secondary);
  font-size: 0.8rem;
}

.muted-note {
  color: var(--text-muted);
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
