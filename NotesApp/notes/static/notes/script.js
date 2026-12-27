document.addEventListener("DOMContentLoaded", () => {

    /* =========================
       Dark Mode
    ========================= */

    const themeToggle = document.getElementById("theme-toggle");
    const themeIcon = document.getElementById("theme-icon");

    let currentTheme = "light";

    try {
        currentTheme = localStorage.getItem("smart-notes-theme")
            || "light";
    } catch (error) {
        currentTheme = "light";
    }

    function applyTheme(theme) {

        document.documentElement.dataset.theme = theme;

        if (themeIcon) {
            themeIcon.textContent = theme === "dark" ? "☀" : "☾";
        }

        if (themeToggle) {
            themeToggle.setAttribute(
                "aria-pressed",
                String(theme === "dark")
            );
        }
    }

    applyTheme(currentTheme);

    if (themeToggle) {

        themeToggle.addEventListener("click", () => {

            currentTheme = currentTheme === "dark"
                ? "light"
                : "dark";

            applyTheme(currentTheme);

            try {
                localStorage.setItem(
                    "smart-notes-theme",
                    currentTheme
                );
            } catch (error) {
                // Theme works even without local storage.
            }

        });

    }


    /* =========================
       AI Loading Screen
    ========================= */

    const loadingOverlay = document.getElementById("ai-loading");

    const aiForms = document.querySelectorAll(
        "form[data-ai-form]"
    );

    aiForms.forEach(form => {

        form.addEventListener("submit", event => {

            if (form.dataset.pending === "true") {
                event.preventDefault();
                return;
            }

            form.dataset.pending = "true";

            if (loadingOverlay) {
                loadingOverlay.hidden = false;
            }

            form.querySelectorAll(
                'button[type="submit"]'
            ).forEach(button => {
                button.disabled = true;
            });

        });

    });

    window.addEventListener("pageshow", () => {

        if (loadingOverlay) {
            loadingOverlay.hidden = true;
        }

        aiForms.forEach(form => {

            delete form.dataset.pending;

            form.querySelectorAll(
                'button[type="submit"]'
            ).forEach(button => {
                button.disabled = false;
            });

        });

    });


    /* =========================
       Term Match Game
    ========================= */

    const game = document.getElementById("term-match");

    if (!game) return;

    const terms = game.querySelectorAll(".tm-term");

    const definitions = game.querySelectorAll(
        ".tm-definition"
    );

    const cards = [...terms, ...definitions];

    const feedback = document.getElementById("tm-feedback");

    const score = document.getElementById("tm-score");

    const attempts = document.getElementById("tm-attempts");

    const percentage = document.getElementById("tm-percentage");

    const progressBar = document.getElementById(
        "tm-progress-bar"
    );

    const checkUrl = game.dataset.checkUrl;

    const csrfInput = game.querySelector(
        "#tm-csrf input[name='csrfmiddlewaretoken']"
    );

    if (!csrfInput) return;

    const csrfToken = csrfInput.value;

    let selectedTerm = null;
    let selectedDefinition = null;
    let locked = false;


    /* Feedback */

    function showFeedback(text, type = "") {

        feedback.textContent = text;

        feedback.className = "tm-feedback";

        if (type) {
            feedback.classList.add(type);
        }

    }


    /* Lock cards while checking */

    function setLocked(value) {

        locked = value;

        cards.forEach(card => {

            card.disabled =
                value || card.classList.contains("matched");

        });

    }


    /* Reset selected cards */

    function resetSelection() {

        cards.forEach(card => {

            card.classList.remove(
                "selected",
                "correct",
                "incorrect"
            );

        });

        selectedTerm = null;
        selectedDefinition = null;

    }


    /* Select a term */

    terms.forEach(card => {

        card.addEventListener("click", () => {

            if (locked || card.classList.contains("matched")) {
                return;
            }

            terms.forEach(item => {
                item.classList.remove("selected");
            });

            selectedTerm = card;

            card.classList.add("selected");

            checkMatch();

        });

    });


    /* Select a definition */

    definitions.forEach(card => {

        card.addEventListener("click", () => {

            if (locked || card.classList.contains("matched")) {
                return;
            }

            definitions.forEach(item => {
                item.classList.remove("selected");
            });

            selectedDefinition = card;

            card.classList.add("selected");

            checkMatch();

        });

    });


    /* AJAX match checking */

    async function checkMatch() {

        if (!selectedTerm || !selectedDefinition || locked) {
            return;
        }

        setLocked(true);

        const termCard = selectedTerm;
        const definitionCard = selectedDefinition;

        showFeedback("Checking your answer...");

        try {

            const formData = new URLSearchParams();

            formData.append(
                "term_id",
                termCard.dataset.id
            );

            formData.append(
                "definition_id",
                definitionCard.dataset.id
            );

            const response = await fetch(checkUrl, {

                method: "POST",

                headers: {
                    "X-CSRFToken": csrfToken,
                    "Content-Type":
                        "application/x-www-form-urlencoded",
                },

                body: formData,

            });

            const result = await response.json();

            if (!response.ok || result.error) {

                throw new Error(
                    result.error || "Could not check the answer."
                );

            }

            updateProgress(result);

            termCard.classList.remove("selected");

            definitionCard.classList.remove("selected");


            /* Correct match */

            if (result.correct) {

                termCard.classList.add("correct");

                definitionCard.classList.add("correct");

                showFeedback(
                    "✓ Correct match!",
                    "correct"
                );

                setTimeout(() => {

                    termCard.classList.add("matched");

                    definitionCard.classList.add("matched");

                    resetSelection();

                    if (result.completed) {
                        showResults(result);
                    } else {

                        setLocked(false);

                        showFeedback(
                            "Select your next matching pair."
                        );

                    }

                }, 2000);


            /* Incorrect match */

            } else {

                termCard.classList.add("incorrect");

                definitionCard.classList.add("incorrect");

                showFeedback(
                    "✕ Incorrect match. Try again!",
                    "incorrect"
                );

                setTimeout(() => {

                    resetSelection();

                    setLocked(false);

                    showFeedback(
                        "Select a term and its definition."
                    );

                }, 2000);

            }

        } catch (error) {

            resetSelection();

            setLocked(false);

            showFeedback(
                "Could not continue. " + error.message,
                "incorrect"
            );

        }

    }


    /* Update score and progress */

    function updateProgress(result) {

        const progress = Math.round(
            (result.score / result.total) * 100
        );

        score.textContent =
            result.score + " / " + result.total;

        attempts.textContent = result.attempts;

        percentage.textContent = progress + "%";

        progressBar.style.width = progress + "%";

    }


    /* Final results */

    function showResults(result) {

        document.getElementById("tm-board").hidden = true;

        feedback.hidden = true;

        document.getElementById("tm-result").hidden = false;

        const accuracy = result.attempts
            ? Math.round(
                (result.score / result.attempts) * 100
            )
            : 0;

        document.getElementById(
            "tm-final-score"
        ).textContent =
            result.score + " / " + result.total;

        document.getElementById(
            "tm-final-attempts"
        ).textContent =
            "Total attempts: " + result.attempts;

        document.getElementById(
            "tm-accuracy"
        ).textContent =
            "Accuracy: " + accuracy + "%";

    }

});