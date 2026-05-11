import { fetchJobs, fetchRuns } from "./api.js";
import { renderDebugLog } from "./debug-panel.js";
import { initGuideModal } from "./guide-modal.js";
import { renderLiveComments } from "./live-comments.js";
import { renderMonitor } from "./monitor-panel.js";
import { initOutputTable, renderRecords } from "./output-table.js";
import { initScrapeForm } from "./scrape-form.js";
import { createStatusPanel } from "./status-panel.js";
import { normalizeStatus } from "./utils.js";

const statusPanel = createStatusPanel();
let pollTimer = null;

initGuideModal();
initOutputTable();
initScrapeForm({ refreshAll, setStatus: statusPanel.setStatus });
document.querySelector("#refresh")?.addEventListener("click", refreshAll);

async function refreshAll() {
  try {
    const [jobsData, runsData] = await Promise.all([fetchJobs(), fetchRuns()]);
    const jobs = jobsData.jobs || [];
    const activeJob = renderMonitor(jobs);

    if (activeJob) {
      statusPanel.setStatus(activeJob.message || "Panel siap.", normalizeStatus(activeJob.status));
    } else {
      statusPanel.setStatus("Panel siap.", "idle");
    }

    renderLiveComments(activeJob);
    renderDebugLog(activeJob);
    renderRecords(runsData.records || []);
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

refreshAll();
