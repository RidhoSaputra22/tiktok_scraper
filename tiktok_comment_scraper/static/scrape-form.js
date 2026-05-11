import { startScrape } from "./api.js";

export function initScrapeForm({ refreshAll, setStatus, onJobCreated }) {
  const form = document.querySelector("#scrape-form");
  if (!form) return;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    setStatus("Mengirim job scrape...", "running");

    const payload = Object.fromEntries(new FormData(form).entries());
    payload.include_replies = form.elements.include_replies.checked;
    payload.include_raw = form.elements.include_raw.checked;
    payload.headless = form.elements.headless.checked;

    try {
      const data = await startScrape(payload);
      if (typeof onJobCreated === "function") {
        onJobCreated(data);
      }
      const duplicateText = data.duplicate_detected ? " Link sudah pernah dipakai." : "";
      setStatus(`Job ${data.id} masuk antrean.${duplicateText}`, "running");
      form.elements.url.value = "";
      await refreshAll();
    } catch (error) {
      setStatus(error.message, "failed");
    }
  });
}
