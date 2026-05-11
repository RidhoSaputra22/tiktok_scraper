export function createStatusPanel() {
  const statusLine = document.querySelector("#status-line");
  const queueStatus = document.querySelector("#queue-status");

  function setStatus(message, state = "idle") {
    if (statusLine) {
      statusLine.textContent = message;
    }
    if (queueStatus) {
      queueStatus.textContent = state === "idle" ? "Idle" : state;
      queueStatus.className = `status-pill ${state}`;
    }
  }

  return { setStatus };
}
