/* main.js — JS mínimo para UX (evitar custom JS desnecessário) */
document.addEventListener("DOMContentLoaded", () => {
    // Auto-dismiss de mensagens flash após 5 segundos
    document.querySelectorAll("[data-auto-dismiss]").forEach((el) => {
        setTimeout(() => {
            el.style.transition = "opacity 0.3s";
            el.style.opacity = "0";
            setTimeout(() => el.remove(), 300);
        }, 5000);
    });
});
