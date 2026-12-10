const joinForm = document.getElementById("join-form");
if (joinForm) {
    const button = joinForm.querySelector("button[type=submit]");
    const originalText = button.textContent;

    joinForm.addEventListener("submit", () => {
        button.disabled = true;
        button.textContent = "Getting your ticket…";
    });

    window.addEventListener("pageshow", () => {
        button.disabled = false;
        button.textContent = originalText;
    });
}

document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!confirm(form.dataset.confirm)) event.preventDefault();
  });
});