export function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("id-ID");
}

export function formatTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleTimeString("id-ID");
}

export function formatRelativeTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  const diffMs = date.getTime() - Date.now();
  const absMs = Math.abs(diffMs);
  const formatter = new Intl.RelativeTimeFormat("id-ID", { numeric: "auto" });
  const units = [
    { unit: "year", ms: 1000 * 60 * 60 * 24 * 365 },
    { unit: "month", ms: 1000 * 60 * 60 * 24 * 30 },
    { unit: "week", ms: 1000 * 60 * 60 * 24 * 7 },
    { unit: "day", ms: 1000 * 60 * 60 * 24 },
    { unit: "hour", ms: 1000 * 60 * 60 },
    { unit: "minute", ms: 1000 * 60 },
  ];

  if (absMs < 45 * 1000) {
    return formatter.format(0, "second");
  }

  for (const entry of units) {
    if (absMs >= entry.ms) {
      const delta = Math.round(diffMs / entry.ms);
      return formatter.format(delta, entry.unit);
    }
  }

  return formatter.format(Math.round(diffMs / 1000), "second");
}

export function capitalizeFirstLetter(value) {
  const text = String(value ?? "").trim();
  if (!text) return "-";
  return text.charAt(0).toLocaleUpperCase("id-ID") + text.slice(1);
}

export function fileBaseName(value) {
  return String(value || "").split(/[\\/]/).pop() || "-";
}

export function normalizeSearch(value) {
  return String(value || "")
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function normalizeStatus(status) {
  if (status === "pending") return "running";
  return status || "idle";
}
