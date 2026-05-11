import { escapeHtml } from "./utils.js";

let onRetry = null;
let jobsById = new Map();

export function initMonitorPanel({ onRetryClick } = {}) {
  const jobsEl = document.querySelector("#jobs");
  if (!jobsEl) return;
  onRetry = typeof onRetryClick === "function" ? onRetryClick : null;

  jobsEl.addEventListener("click", async (event) => {
    const retryButton = event.target.closest("[data-retry-job]");
    if (!retryButton || !onRetry) return;

    const jobId = String(retryButton.dataset.retryJob || "");
    const job = jobsById.get(jobId);
    if (!job) return;

    retryButton.disabled = true;
    try {
      await onRetry(job);
    } finally {
      retryButton.disabled = false;
    }
  });
}

export function renderMonitor(jobs) {
  const jobsEl = document.querySelector("#jobs");
  const activeJobLabel = document.querySelector("#active-job-label");
  const activeProgress = document.querySelector("#active-progress");
  const progressBar = document.querySelector("#progress-bar");
  const metricLive = document.querySelector("#metric-live");

  if (!jobsEl) return null;
  jobsById = new Map(jobs.map((job) => [job.id, job]));

  if (!jobs.length) {
    jobsEl.innerHTML = '<div class="empty">Belum ada job.</div>';
    activeJobLabel.textContent = "Tidak ada job aktif";
    activeProgress.textContent = "0/0";
    progressBar.style.width = "0%";
    metricLive.textContent = "0";
    return null;
  }

  const active = jobs.find((job) => ["pending", "running"].includes(job.status)) || jobs[0];
  const progressCount = Number(active.progress_count || 0);
  const maxComments = Number(active.max_comments || 0);
  const percent = maxComments > 0 ? Math.min(100, Math.round((progressCount / maxComments) * 100)) : 0;

  activeJobLabel.textContent = `${active.id} - ${active.output_format.toUpperCase()}`;
  activeProgress.textContent = `${progressCount}/${maxComments || "-"}`;
  progressBar.style.width = `${percent}%`;
  metricLive.textContent = String(progressCount);

  jobsEl.innerHTML = jobs.slice(0, 8).map(renderJobItem).join("");
  return active;
}

function renderJobItem(job) {
  const status = String(job.status || "pending").toLowerCase();
  const isFailed = status === "failed";
  const retryButton = isFailed
    ? `<button class="job-retry" type="button" data-retry-job="${escapeHtml(job.id)}">Retry</button>`
    : "";
  const duplicate = job.duplicate_detected ? '<span class="chip">Duplikat</span>' : "";
  const error = job.error ? `<p class="job-error">${escapeHtml(job.error)}</p>` : "";
  const count = Number(job.progress_count || 0);
  const max = Number(job.max_comments || 0);
  return `
    <article class="job-item">
      <div class="job-top">
        <div class="job-title-wrap">
          <span class="job-state-dot ${escapeHtml(status)}" aria-hidden="true"></span>
          <span class="job-id">${escapeHtml(job.id)}</span>
        </div>
        <div class="job-trailing">
          <span class="chip ${escapeHtml(status)}">${escapeHtml(status)}</span>
          ${retryButton}
        </div>
      </div>
      <div class="job-url">${escapeHtml(job.url)}</div>
      <div class="job-meta">
        <span class="chip">${escapeHtml(job.output_format.toUpperCase())}</span>
        <span class="chip">${count}/${max || "-"}</span>
        ${duplicate}
      </div>
      <p class="job-message">${escapeHtml(job.message || "")}</p>
      ${error}
    </article>
  `;
}
