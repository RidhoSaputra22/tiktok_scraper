import { escapeHtml, formatTime } from "./utils.js";

export function renderDebugLog(job) {
  const debugLogEl = document.querySelector("#debug-log");
  const debugCount = document.querySelector("#debug-count");
  const events = job?.debug_events || [];

  debugCount.textContent = `${events.length} event`;
  if (!events.length) {
    debugLogEl.innerHTML = '<div class="empty">Belum ada debug event.</div>';
    return;
  }

  debugLogEl.innerHTML = events.slice().reverse().map(renderDebugItem).join("");
}

function renderDebugItem(event) {
  const data = event.data && Object.keys(event.data).length ? JSON.stringify(event.data, null, 2) : "";
  return `
    <article class="debug-item ${escapeHtml(event.type || "debug")}">
      <div><strong>${escapeHtml(event.type || "debug")}</strong> ${escapeHtml(event.message || "")}</div>
      <div class="debug-time">${escapeHtml(formatTime(event.timestamp))}</div>
      ${data ? `<pre class="debug-data">${escapeHtml(data)}</pre>` : ""}
    </article>
  `;
}
