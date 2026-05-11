import { fetchJobs, fetchRuns, startScrape } from "./api.js";
import { renderDebugLog } from "./debug-panel.js";
import { initGuideModal } from "./guide-modal.js";
import { renderLiveComments } from "./live-comments.js";
import { initMonitorPanel, renderMonitor } from "./monitor-panel.js";
import { initOutputTable, renderRecords } from "./output-table.js";
import { initRetryModal } from "./retry-modal.js";
import { initScrapeForm } from "./scrape-form.js";
import { createStatusPanel } from "./status-panel.js";
import { normalizeStatus } from "./utils.js";

const statusPanel = createStatusPanel();
let pollTimer = null;
const trackedJobIds = new Set();
const promptedFailedJobs = new Set();
const hiddenRetriedFailedJobIds = new Set();
let latestJobs = [];

const retryModal = initRetryModal({ onConfirmRetry: handleRetryFromModal });

initGuideModal();
initOutputTable();
initMonitorPanel({ onRetryClick: handleRetryFromMonitor });
initScrapeForm({
  refreshAll,
  setStatus: statusPanel.setStatus,
  onJobCreated: (job) => {
    if (job?.id) {
      trackedJobIds.add(job.id);
    }
  },
});
document.querySelector("#refresh")?.addEventListener("click", refreshAll);

async function refreshAll() {
  try {
    const [jobsData, runsData] = await Promise.all([fetchJobs(), fetchRuns()]);
    const jobs = jobsData.jobs || [];
    latestJobs = jobs;
    const visibleJobs = jobs.filter((job) => !hiddenRetriedFailedJobIds.has(job.id));
    trackRunningJobs(jobs);
    const activeJob = renderMonitor(visibleJobs);

    if (activeJob) {
      statusPanel.setStatus(activeJob.message || "Panel siap.", normalizeStatus(activeJob.status));
    } else {
      statusPanel.setStatus("Panel siap.", "idle");
    }

    renderLiveComments(activeJob);
    renderDebugLog(activeJob);
    renderRecords(runsData.records || []);
    maybeShowFailedRetryModal(jobs);
    schedulePolling(jobs.some((job) => ["pending", "running"].includes(job.status)) ? 1500 : 3000);
  } catch (error) {
    statusPanel.setStatus(error.message || "Gagal mengambil status panel.", "failed");
    schedulePolling(4000);
  }
}

function schedulePolling(delay) {
  window.clearTimeout(pollTimer);
  pollTimer = window.setTimeout(refreshAll, delay);
}

function trackRunningJobs(jobs) {
  jobs.forEach((job) => {
    if (["pending", "running"].includes(job.status)) {
      trackedJobIds.add(job.id);
    }
  });
}

function maybeShowFailedRetryModal(jobs) {
  if (retryModal.isOpen()) return;
  const failedJob = jobs.find((job) => {
    return job.status === "failed" && trackedJobIds.has(job.id) && !promptedFailedJobs.has(job.id);
  });
  if (!failedJob) return;

  promptedFailedJobs.add(failedJob.id);
  const retryPayload = buildRetryPayload(failedJob);
  retryModal.open({
    jobId: failedJob.id,
    payload: retryPayload,
    reason: failedJob.error || failedJob.message || "alasan belum diketahui",
  });
}

function buildRetryPayload(job) {
  const source = job && typeof job.request_payload === "object" ? job.request_payload : {};
  const payload = {
    url: String(source.url || job.url || "").trim(),
    format: String(source.format || job.output_format || "csv").toLowerCase().trim(),
    max_comments: toNumber(source.max_comments, job.max_comments, 100),
    manual_wait: toNumber(source.manual_wait, 20),
    idle_rounds: toNumber(source.idle_rounds, 8),
    locale: String(source.locale || "en-US"),
    user_data_dir: String(source.user_data_dir || ".browser-data/tiktok"),
    include_replies: toBoolean(source.include_replies),
    include_raw: toBoolean(source.include_raw),
    headless: toBoolean(source.headless),
  };
  if (!payload.url) return null;
  return payload;
}

async function runRetry(payload, sourceJobId = "") {
  const suffix = sourceJobId ? ` dari ${sourceJobId}` : "";
  statusPanel.setStatus(`Mengulang percobaan${suffix}...`, "running");
  const data = await startScrape(payload);
  if (data?.id) {
    trackedJobIds.add(data.id);
  }
  const duplicateText = data.duplicate_detected ? " Link sudah pernah dipakai." : "";
  statusPanel.setStatus(`Job ${data.id} masuk antrean ulang.${duplicateText}`, "running");
  await refreshAll();
}

async function handleRetryFromMonitor(job) {
  const payload = buildRetryPayload(job);
  if (!payload) {
    statusPanel.setStatus("Percobaan ini tidak punya payload lengkap untuk retry otomatis.", "failed");
    return;
  }
  const rollbackIds = hideRelatedFailedJobs(job.id, payload);
  try {
    await refreshAll();
    await runRetry(payload, job.id);
  } catch (error) {
    rollbackHiddenJobs(rollbackIds);
    await refreshAll();
    statusPanel.setStatus(error.message || "Retry gagal dijalankan.", "failed");
  }
}

async function handleRetryFromModal(payload, sourceJobId) {
  const rollbackIds = hideRelatedFailedJobs(sourceJobId, payload);
  try {
    await refreshAll();
    await runRetry(payload, sourceJobId);
  } catch (error) {
    rollbackHiddenJobs(rollbackIds);
    await refreshAll();
    statusPanel.setStatus(error.message || "Retry gagal dijalankan.", "failed");
    throw error;
  }
}

function hideRelatedFailedJobs(sourceJobId = "", payload = null) {
  const sourceUrl = String(payload?.url || "").trim();
  const ids = new Set();

  if (sourceJobId) {
    ids.add(sourceJobId);
  }

  if (sourceUrl) {
    latestJobs.forEach((job) => {
      if (job.status !== "failed") return;
      const jobPayloadUrl = String(job?.request_payload?.url || "").trim();
      const jobUrl = jobPayloadUrl || String(job.url || "").trim();
      if (jobUrl === sourceUrl) {
        ids.add(job.id);
      }
    });
  }

  const newlyHidden = [];
  ids.forEach((jobId) => {
    if (!hiddenRetriedFailedJobIds.has(jobId)) {
      hiddenRetriedFailedJobIds.add(jobId);
      newlyHidden.push(jobId);
    }
    promptedFailedJobs.add(jobId);
  });
  return newlyHidden;
}

function rollbackHiddenJobs(jobIds) {
  jobIds.forEach((jobId) => {
    hiddenRetriedFailedJobIds.delete(jobId);
  });
}

function toBoolean(value) {
  if (typeof value === "boolean") return value;
  if (value === null || value === undefined) return false;
  return ["1", "true", "yes", "on"].includes(String(value).toLowerCase());
}

function toNumber(...values) {
  for (const value of values) {
    const number = Number(value);
    if (!Number.isNaN(number) && Number.isFinite(number)) {
      return number;
    }
  }
  return 0;
}

refreshAll();
