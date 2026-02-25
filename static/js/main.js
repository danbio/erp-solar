/* main.js — JS mínimo para UX (evitar custom JS desnecessário) */

// ── CEP auto-fill via ViaCEP ──────────────────────────────────────────────
function applyCepLookup(inputEl) {
    inputEl.addEventListener("blur", function () {
        const cep = this.value.replace(/\D/g, "");
        if (cep.length !== 8) return;
        const form = this.closest("form");
        if (!form) return;
        fetch(`https://viacep.com.br/ws/${cep}/json/`)
            .then((r) => r.json())
            .then((d) => {
                if (d.erro) return;
                const set = (suffix, val) => {
                    const el =
                        form.querySelector(`[data-cep-field="${suffix}"]`) ||
                        form.querySelector(`[name$="${suffix}"]`);
                    if (el && !el.value) el.value = val;
                    else if (el && el.getAttribute("data-cep-overwrite") === "true") el.value = val;
                };
                set("address", d.logradouro);
                set("neighborhood", d.bairro);
                set("city", d.localidade);
                set("state", d.uf);

                // Revela blocos marcados com data-cep-reveal no input
                const revealId = this.getAttribute("data-cep-reveal");
                if (revealId) {
                    const revealEl = document.getElementById(revealId);
                    if (revealEl) revealEl.classList.remove("hidden");
                }

                // Dispara evento customizado para scripts de página
                this.dispatchEvent(new CustomEvent("cep:filled", {
                    bubbles: true,
                    detail: { data: d, cep },
                }));

                // Foca no campo número para o usuário completar
                const numEl =
                    form.querySelector('[data-cep-field="address_number"]') ||
                    form.querySelector('[name$="address_number"]') ||
                    form.querySelector('[name$="install_address_number"]');
                if (numEl) setTimeout(() => numEl.focus(), 50);
            })
            .catch(() => {}); // silencia erros de rede
    });
}

// ── Capitalize (Título) nos campos de nome ───────────────────────────────
function applyCapitalize(inputEl) {
    inputEl.addEventListener("blur", function () {
        if (!this.value) return;
        const minors = new Set(["de", "da", "do", "das", "dos", "e", "em", "no", "na"]);
        this.value = this.value
            .toLowerCase()
            .split(" ")
            .map((w, i) => (i === 0 || !minors.has(w) ? w.charAt(0).toUpperCase() + w.slice(1) : w))
            .join(" ");
    });
}

// ── Máscara de telefone (XX) XXXXX-XXXX ──────────────────────────────────
function applyPhoneMask(inputEl) {
    inputEl.addEventListener("input", function () {
        let v = this.value.replace(/\D/g, "").slice(0, 11);
        if (v.length > 10) {
            v = v.replace(/^(\d{2})(\d{5})(\d{0,4}).*/, "($1) $2-$3");
        } else if (v.length > 6) {
            v = v.replace(/^(\d{2})(\d{4})(\d{0,4}).*/, "($1) $2-$3");
        } else if (v.length > 2) {
            v = v.replace(/^(\d{2})(\d{0,5})/, "($1) $2");
        } else if (v.length > 0) {
            v = v.replace(/^(\d{0,2})/, "($1");
        }
        this.value = v;
    });
}

// ── Auto-detect PF/PJ pelo CPF/CNPJ ─────────────────────────────────────
function applyPersonTypeDetect(cpfCnpjEl, personTypeEl) {
    if (!cpfCnpjEl || !personTypeEl) return;
    cpfCnpjEl.addEventListener("input", function () {
        const digits = this.value.replace(/\D/g, "");
        if (digits.length <= 11) {
            personTypeEl.value = "pf";
        } else {
            personTypeEl.value = "pj";
        }
    });
}

// ── Inicializa comportamentos ─────────────────────────────────────────────
function initFormBehaviors(root) {
    root.querySelectorAll("[data-cep-input]").forEach(applyCepLookup);
    root.querySelectorAll("[data-capitalize]").forEach(applyCapitalize);
    root.querySelectorAll("[data-phone-mask]").forEach(applyPhoneMask);

    const cpfEl = root.querySelector("[data-cpf-cnpj]");
    const ptEl = root.querySelector("[data-person-type]");
    applyPersonTypeDetect(cpfEl, ptEl);
}

// ── Inicialização principal ───────────────────────────────────────────────
function _mainInit() {
    // Auto-dismiss de mensagens flash após 5 segundos
    document.querySelectorAll("[data-auto-dismiss]").forEach((el) => {
        setTimeout(() => {
            el.style.transition = "opacity 0.3s";
            el.style.opacity = "0";
            setTimeout(() => el.remove(), 300);
        }, 5000);
    });

    initFormBehaviors(document);
}

// Funciona tanto com script no <head> quanto no final do <body>
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", _mainInit);
} else {
    _mainInit();
}

// Reinicializa após qualquer swap HTMX (ex: partials de perfil)
document.addEventListener("htmx:afterSwap", (e) => {
    initFormBehaviors(e.detail.elt);
});
