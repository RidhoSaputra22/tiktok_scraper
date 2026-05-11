export function initRetryModal({ onConfirmRetry } = {}) {
  const modal = document.querySelector("#retry-modal");
  const messageEl = document.querySelector("#retry-message");
  const hintEl = document.querySelector("#retry-hint");
  const cancelButton = document.querySelector("#retry-cancel");
  const confirmButton = document.querySelector("#retry-confirm");
  const fallback = {
    open: () => {},
    close: () => {},
    isOpen: () => false,
  };

  if (!modal || !messageEl || !cancelButton || !confirmButton) return fallback;

  let currentPayload = null;
  let currentJobId = "";
  let isSubmitting = false;

  function open({ reason = "", payload = null, jobId = "" } = {}) {
    currentPayload = payload;
    currentJobId = String(jobId || "");

    const normalizedReason = String(reason || "alasan belum diketahui").trim();
    const suffix = normalizedReason.endsWith(".") ? "" : ".";
    messageEl.textContent = `Oops Percobaan gagal karena ${normalizedReason}${suffix}`;

    if (payload) {
      confirmButton.disabled = false;
      hintEl.textContent = "";
    } else {
      confirmButton.disabled = true;
      hintEl.textContent = "Input percobaan ini tidak tersimpan, jadi belum bisa retry otomatis.";
    }

    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    if (!confirmButton.disabled) {
      confirmButton.focus();
    } else {
      cancelButton.focus();
    }
  }

  function close(force = false) {
    if (isSubmitting && !force) return;
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    currentPayload = null;
    currentJobId = "";
    confirmButton.disabled = false;
    confirmButton.textContent = "Retry";
    hintEl.textContent = "";
  }

  cancelButton.addEventListener("click", close);
  confirmButton.addEventListener("click", async () => {
    if (!currentPayload || isSubmitting || typeof onConfirmRetry !== "function") return;

    isSubmitting = true;
    confirmButton.disabled = true;
    confirmButton.textContent = "Mengulang...";
    try {
      await onConfirmRetry(currentPayload, currentJobId);
      close(true);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Gagal mengulang percobaan.";
      hintEl.textContent = message;
      confirmButton.disabled = false;
      confirmButton.textContent = "Retry";
    } finally {
      isSubmitting = false;
    }
  });

  modal.addEventListener("click", (event) => {
    if (event.target === modal) close();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && modal.classList.contains("open")) {
      close();
    }
  });

  return {
    open,
    close,
    isOpen: () => modal.classList.contains("open"),
  };
}
