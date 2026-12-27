
/* ==========================================
   ABDULLAH PROJECT
   Smart Notes — Interactive Experience
   ========================================== */

(() => {
    "use strict";

    const root = document.documentElement;
    const body = document.body;

    /* LIGHT / DARK MODE */

    const themeButton = document.getElementById("theme-toggle");
    const themeKey = "abdullah-smart-notes-theme";

    function applyTheme(theme) {

        root.dataset.theme = theme;

        if (!themeButton) return;

        const light = theme === "light";

        themeButton.setAttribute(
            "aria-label",
            light
                ? "Switch to dark theme"
                : "Switch to light theme"
        );

        themeButton.querySelector(".theme-symbol").textContent =
            light ? "☾" : "☼";

        themeButton.querySelector(".theme-copy").textContent =
            light ? "Dark mode" : "Light mode";
    }

    let savedTheme = "dark";

    try {
        if (localStorage.getItem(themeKey) === "light") {
            savedTheme = "light";
        }
    } catch (_) {}

    applyTheme(savedTheme);

    themeButton?.addEventListener("click", () => {

        const nextTheme =
            root.dataset.theme === "light"
                ? "dark"
                : "light";

        applyTheme(nextTheme);

        try {
            localStorage.setItem(themeKey, nextTheme);
        } catch (_) {}

    });


    /* MOBILE SIDEBAR */

    const menu = document.getElementById("mobile-menu");
    const backdrop = document.getElementById("nav-backdrop");
    const sidebar = document.getElementById("sidebar");

    function setMenu(open, restoreFocus = false) {

        body.classList.toggle("nav-open", open);

        menu?.setAttribute(
            "aria-expanded",
            String(open)
        );

        menu?.setAttribute(
            "aria-label",
            open ? "Close navigation" : "Open navigation"
        );

        if (backdrop) {
            backdrop.hidden = !open;
        }

        if (open) {
            sidebar?.querySelector(".nav-link")?.focus();
        } else if (restoreFocus) {
            menu?.focus();
        }

    }

    menu?.addEventListener("click", () => {

        setMenu(
            !body.classList.contains("nav-open"),
            true
        );

    });

    backdrop?.addEventListener("click", () => {
        setMenu(false, true);
    });


    /* KEYBOARD SHORTCUTS */

    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape" &&
            body.classList.contains("nav-open")
        ) {
            setMenu(false, true);
        }

        const target = event.target;

        if (
            event.key === "/" &&
            !event.ctrlKey &&
            !event.metaKey &&
            !event.altKey &&
            !target?.matches?.(
                'input, textarea, select, [contenteditable="true"]'
            )
        ) {

            const input =
                document.getElementById("notes-search") ||
                document.querySelector('input[name="q"]');

            if (input) {
                event.preventDefault();
                input.focus();
            }

        }

    });

    window.matchMedia("(min-width: 821px)")
        .addEventListener("change", event => {

            if (event.matches) {
                setMenu(false);
            }

        });


    /* DISMISS NOTIFICATIONS */

    document.querySelectorAll(".dismiss-message")
        .forEach(button => {

            button.addEventListener("click", () => {

                button.closest(".message")?.remove();

            });

        });


    /* AI LOADING INDICATOR */

    const progress = document.getElementById("ai-progress");

    const aiPaths =
        /\/(summarize|ask|tags|quiz|explain|translate)\/?$/;

    function resetBusy() {

        if (progress) {
            progress.hidden = true;
        }

        document.querySelectorAll("form[data-ai-busy]")
            .forEach(form => {

                form.removeAttribute("data-ai-busy");
                form.removeAttribute("aria-busy");

                form.querySelectorAll(
                    "button[data-ui-disabled]"
                ).forEach(button => {

                    button.disabled = false;
                    button.removeAttribute("data-ui-disabled");

                });

            });

    }

    document.addEventListener("submit", event => {

        const form = event.target;

        if (!(form instanceof HTMLFormElement)) return;

        if (form.method.toLowerCase() !== "post") return;

        const url = new URL(
            form.action,
            window.location.href
        );

        if (!aiPaths.test(url.pathname)) return;

        if (form.hasAttribute("data-ai-busy")) {
            event.preventDefault();
            return;
        }

        form.setAttribute("data-ai-busy", "");
        form.setAttribute("aria-busy", "true");

        if (progress) {
            progress.hidden = false;
        }

        requestAnimationFrame(() => {

            if (event.defaultPrevented) {
                resetBusy();
                return;
            }

            form.querySelectorAll(
                'button[type="submit"], button:not([type])'
            ).forEach(button => {

                if (!button.disabled) {

                    button.setAttribute("data-ui-disabled", "");
                    button.disabled = true;

                }

            });

        });

    });

    window.addEventListener("pageshow", resetBusy);


    /* PREMIUM CARD ENTRANCE ANIMATION */

    const reduceMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    ).matches;

    if (
        !reduceMotion &&
        typeof Element.prototype.animate === "function"
    ) {

        document.querySelectorAll(".note-card")
            .forEach((card, index) => {

                card.animate(

                    [
                        {
                            opacity: 0.15,
                            transform: "translateY(12px)"
                        },
                        {
                            opacity: 1,
                            transform: "translateY(0)"
                        }
                    ],

                    {
                        duration: 420,
                        delay: Math.min(index, 8) * 55,
                        easing: "cubic-bezier(.2,.8,.2,1)",
                        fill: "backwards"
                    }

                );

            });

    }

})();
