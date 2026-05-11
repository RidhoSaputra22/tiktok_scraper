export function initGuideModal() {
  const modal = document.querySelector("#guide-modal");
  const openButton = document.querySelector("#guide-open");
  const closeButton = document.querySelector("#guide-close");
  const prevButton = document.querySelector("#guide-prev");
  const nextButton = document.querySelector("#guide-next");
  const progress = document.querySelector("#guide-progress");
  const steps = Array.from(document.querySelectorAll("[data-guide-step]"));
  let activeStep = 0;

  if (!modal || !openButton || !steps.length) return;

  progress.innerHTML = steps.map((_, index) => `<button type="button" data-guide-dot="${index}"></button>`).join("");
  const dots = Array.from(progress.querySelectorAll("[data-guide-dot]"));

  function openModal() {
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    showStep(activeStep);
    closeButton.focus();
  }

  function closeModal() {
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    openButton.focus();
  }

  function showStep(index) {
    activeStep = Math.min(Math.max(index, 0), steps.length - 1);
    steps.forEach((step, stepIndex) => step.classList.toggle("active", stepIndex === activeStep));
    steps[activeStep].scrollTop = 0;
    dots.forEach((dot, dotIndex) => dot.classList.toggle("active", dotIndex === activeStep));
    prevButton.disabled = activeStep === 0;
    nextButton.textContent = activeStep === steps.length - 1 ? "Selesai" : "Berikutnya";
  }

  openButton.addEventListener("click", openModal);
  closeButton.addEventListener("click", closeModal);
  prevButton.addEventListener("click", () => showStep(activeStep - 1));
  nextButton.addEventListener("click", () => {
    if (activeStep === steps.length - 1) {
      closeModal();
      return;
    }
    showStep(activeStep + 1);
  });
  dots.forEach((dot, index) => dot.addEventListener("click", () => showStep(index)));
  modal.addEventListener("click", (event) => {
    if (event.target === modal) {
      closeModal();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && modal.classList.contains("open")) {
      closeModal();
    }
  });

  showStep(0);
}
