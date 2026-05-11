import { capitalizeFirstLetter, escapeHtml, fileBaseName, formatDate, formatRelativeTime, normalizeSearch } from "./utils.js";

let outputRecords = [];

export function initOutputTable() {
  const outputSearch = document.querySelector("#output-search");
  const clearOutputSearch = document.querySelector("#clear-output-search");

  outputSearch.addEventListener("input", () => renderRecords(outputRecords));
  clearOutputSearch.addEventListener("click", () => {
    outputSearch.value = "";
    outputSearch.focus();
    renderRecords(outputRecords);
  });
}

export function renderRecords(records) {
  const recordsEl = document.querySelector("#records");
  const outputCount = document.querySelector("#output-count");
  const metricRuns = document.querySelector("#metric-runs");
  const outputSearch = document.querySelector("#output-search");

  outputRecords = records;
  const query = normalizeSearch(outputSearch.value);
  const filteredRecords = query ? records.filter((record) => recordMatchesQuery(record, query)) : records;

  outputCount.textContent = query ? `${filteredRecords.length} dari ${records.length} data` : `${records.length} data`;
  metricRuns.textContent = String(records.length);

  if (!records.length) {
    recordsEl.innerHTML = '<tr><td colspan="5" class="empty">Belum ada output.</td></tr>';
    return;
  }
  if (!filteredRecords.length) {
    recordsEl.innerHTML = '<tr><td colspan="5" class="empty">Tidak ada output yang cocok dengan pencarian.</td></tr>';
    return;
  }

  recordsEl.innerHTML = filteredRecords.map(renderRecordRow).join("");
}

function renderRecordRow(record) {
  const title = capitalizeFirstLetter(record.video_title || record.run_id);
  const fileName = fileBaseName(record.output_file);
  const duplicate = record.duplicate ? '<span> - Duplikat</span>' : "";
  const relativeCreatedAt = formatRelativeTime(record.created_at);
  const absoluteCreatedAt = formatDate(record.created_at);
  return `
    <tr>
      <td>
        <div class="time-humanized">${escapeHtml(relativeCreatedAt)}</div>
        <div class="muted time-absolute">${escapeHtml(absoluteCreatedAt)}</div>
      </td>
      <td>
        <div class="video-title">${escapeHtml(title)}  ${duplicate}</div>
        <div class="video-url">${escapeHtml(record.canonical_url || record.source_url)}</div>
        
      </td>
      <td>${escapeHtml(String(record.comment_count))}</td>
      <td>
        <div class="file-name">${escapeHtml(fileName)}</div>
        <div class="muted">${escapeHtml(record.output_format.toUpperCase())}</div>
      </td>
      <td>
        <div class="actions">
          <a class="action-icon-button" href="/download/${encodeURIComponent(record.run_id)}" title="Download hasil" aria-label="Download hasil">
            <svg class="action-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 3v12m0 0 4-4m-4 4-4-4M5 19h14" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path>
            </svg>
          </a>
          <a class="action-icon-button" href="/metadata/${encodeURIComponent(record.run_id)}" title="Download metadata" aria-label="Download metadata">
            <svg class="action-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect x="5" y="3.5" width="14" height="17" rx="2.5" stroke="currentColor" stroke-width="2"></rect>
              <path d="M9 8h6M9 12h6M9 16h4" stroke="currentColor" stroke-width="2" stroke-linecap="round"></path>
            </svg>
          </a>
        </div>
      </td>
    </tr>
  `;
}

function recordMatchesQuery(record, query) {
  return searchableRecordText(record).includes(query);
}

function searchableRecordText(record) {
  const values = [
    record.run_id,
    record.source_url,
    record.canonical_url,
    record.video_title,
    record.output_format,
    record.output_file,
    record.output_dir,
    record.comment_count,
    record.created_at,
    formatDate(record.created_at),
    fileBaseName(record.output_file),
    record.duplicate ? "duplikat duplicate" : "",
    record.duplicate_of,
    record.include_raw ? "include raw" : "",
  ];
  return normalizeSearch(values.filter((value) => value !== null && value !== undefined).join(" "));
}
