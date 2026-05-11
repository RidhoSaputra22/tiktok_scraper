export async function fetchJobs() {
  const response = await fetch("/api/jobs");
  return readJsonResponse(response);
}

export async function fetchRuns() {
  const response = await fetch("/api/runs");
  return readJsonResponse(response);
}

export async function startScrape(payload) {
  const response = await fetch("/api/scrape", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return readJsonResponse(response);
}

async function readJsonResponse(response) {
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Request gagal.");
  }
  return data;
}
