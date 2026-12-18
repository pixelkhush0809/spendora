
"use strict";

function initialiseSpendora() {

    // =====================================
    // 1. SHOW / HIDE PASSWORD
    // =====================================

    const passwordButtons = document.querySelectorAll(
        "[data-toggle-password], .password-toggle"
    );

    passwordButtons.forEach(function (button) {
        if (button.dataset.passwordToggleReady === "true") return;
        button.dataset.passwordToggleReady = "true";

        button.addEventListener("click", function (event) {
            event.preventDefault();

            let input = null;
            const targetId = button.getAttribute("data-toggle-password");

            if (targetId) {
                input = document.getElementById(targetId);
            }

            if (!input) {
                const wrapper = button.closest(".password-wrapper");
                if (wrapper) input = wrapper.querySelector("input");
            }

            if (!input && button.parentElement) {
                input = button.parentElement.querySelector("input");
            }

            if (!input) {
                console.error("Password input not found.");
                return;
            }

            const hidden = input.type === "password";
            input.type = hidden ? "text" : "password";
            button.textContent = hidden ? "Hide" : "Show";
            button.setAttribute("aria-pressed", String(hidden));
        });
    });


    // =====================================
    // 2. REGISTRATION PASSWORD VALIDATION
    // =====================================

    const registerForm = document.querySelector(
        'form[data-form="register"], form#registerForm'
    );

    if (registerForm && registerForm.dataset.validationReady !== "true") {
        registerForm.dataset.validationReady = "true";

        const password = registerForm.querySelector('[name="password"]');
        const confirmPassword = registerForm.querySelector(
            '[name="confirm_password"], [name="confirm"]'
        );

        if (confirmPassword) {
            confirmPassword.addEventListener("input", function () {
                confirmPassword.setCustomValidity("");
            });
        }

        registerForm.addEventListener("submit", function (event) {
            if (
                password &&
                confirmPassword &&
                password.value !== confirmPassword.value
            ) {
                event.preventDefault();
                confirmPassword.setCustomValidity("Passwords do not match.");
                confirmPassword.reportValidity();
                confirmPassword.focus();
            }
        });
    }


    // =====================================
    // 3. BASIC FORM VALIDATION
    // =====================================

    document.querySelectorAll("form[data-validate]").forEach(
        function (form) {
            if (form.dataset.validationReady === "true") return;
            form.dataset.validationReady = "true";

            form.addEventListener("submit", function (event) {
                if (!form.checkValidity()) {
                    event.preventDefault();
                    form.reportValidity();
                }
            });
        }
    );


    // =====================================
    // 4. DELETE CONFIRMATION
    // =====================================

    document.querySelectorAll("[data-confirm]").forEach(
        function (element) {
            if (element.dataset.confirmReady === "true") return;
            element.dataset.confirmReady = "true";

            element.addEventListener("click", function (event) {
                const message =
                    element.getAttribute("data-confirm") ||
                    "Are you sure you want to delete this item?";

                if (!window.confirm(message)) {
                    event.preventDefault();
                }
            });
        }
    );


    // =====================================
    // 5. AUTO-HIDE FLASH MESSAGES
    // =====================================

    document.querySelectorAll(
        ".flash[data-auto-dismiss], .flash-message[data-auto-dismiss]"
    ).forEach(function (message) {
        if (message.dataset.dismissReady === "true") return;
        message.dataset.dismissReady = "true";

        const delay = Number(message.dataset.autoDismiss) || 5000;

        window.setTimeout(function () {
            message.style.transition = "opacity 0.3s ease";
            message.style.opacity = "0";

            window.setTimeout(function () {
                message.remove();
            }, 350);
        }, delay);
    });


    // =====================================
    // 6. AUTOMATIC DATE
    // =====================================

    const today = new Date();

    const localToday = [
        today.getFullYear(),
        String(today.getMonth() + 1).padStart(2, "0"),
        String(today.getDate()).padStart(2, "0")
    ].join("-");

    document.querySelectorAll(
        'input[type="date"][data-default-today]'
    ).forEach(function (input) {
        if (!input.value) {
            input.value = localToday;
        }
    });


    // =====================================
    // 7. SPENDORA NOTIFICATION CENTRE
    // =====================================

    const notificationButton =
        document.getElementById("notificationButton");

    const notificationPanel =
        document.getElementById("notificationPanel");

    const notificationList =
        document.getElementById("notificationList");

    const notificationCount =
        document.getElementById("notificationCount");

    const notificationClose =
        document.getElementById("notificationClose");

    const soundToggle =
        document.getElementById("notificationSoundToggle");

    const SOUND_KEY = "spendora_sound_enabled";
    const LAST_ID_KEY = "spendora_last_notification_id";

    let soundEnabled = localStorage.getItem(SOUND_KEY) === "true";
    let audioContext = null;
    let latestNotificationId = Number(
        localStorage.getItem(LAST_ID_KEY) || 0
    );

    let firstNotificationLoad = true;
    let notificationRequestRunning = false;


    // =====================================
    // 8. BELL SOUND
    // =====================================

    function getAudioContext() {
        const AudioContextClass =
            window.AudioContext || window.webkitAudioContext;

        if (!AudioContextClass) {
            console.error("Web Audio is not supported by this browser.");
            return null;
        }

        if (!audioContext) {
            audioContext = new AudioContextClass();
        }

        return audioContext;
    }


    async function playBellSound() {
        if (!soundEnabled) return;

        try {
            const context = getAudioContext();
            if (!context) return;

            if (context.state === "suspended") {
                await context.resume();
            }

            // Two soft notes
            const notes = [
                { frequency: 880, start: 0 },
                { frequency: 1174, start: 0.20 }
            ];

            notes.forEach(function (note) {
                const oscillator = context.createOscillator();
                const gain = context.createGain();

                oscillator.type = "sine";
                oscillator.frequency.value = note.frequency;

                const startTime = context.currentTime + note.start;
                const endTime = startTime + 0.38;

                gain.gain.setValueAtTime(0.0001, startTime);
                gain.gain.exponentialRampToValueAtTime(
                    0.16,
                    startTime + 0.035
                );
                gain.gain.exponentialRampToValueAtTime(
                    0.0001,
                    endTime
                );

                oscillator.connect(gain);
                gain.connect(context.destination);

                oscillator.start(startTime);
                oscillator.stop(endTime + 0.02);
            });

        } catch (error) {
            console.error("Bell sound error:", error);
        }
    }


    // =====================================
    // 9. SOUND ON / OFF
    // =====================================

    function updateSoundToggle() {
        if (!soundToggle) return;

        if (soundToggle.type === "checkbox") {
            soundToggle.checked = soundEnabled;
        } else {
            soundToggle.textContent = soundEnabled
                ? "🔔 Sound On"
                : "🔕 Sound Off";

            soundToggle.setAttribute(
                "aria-pressed",
                String(soundEnabled)
            );
        }
    }

    if (soundToggle && soundToggle.dataset.soundReady !== "true") {
        soundToggle.dataset.soundReady = "true";

        soundToggle.addEventListener("click", async function () {
            soundEnabled = soundToggle.type === "checkbox"
                ? soundToggle.checked
                : !soundEnabled;

            localStorage.setItem(SOUND_KEY, String(soundEnabled));
            updateSoundToggle();

            // A click allows the browser to start audio.
            if (soundEnabled) {
                await playBellSound();
            }
        });

        if (soundToggle.type === "checkbox") {
            soundToggle.addEventListener("change", async function () {
                soundEnabled = soundToggle.checked;
                localStorage.setItem(SOUND_KEY, String(soundEnabled));
                updateSoundToggle();

                if (soundEnabled) {
                    await playBellSound();
                }
            });
        }
    }

    updateSoundToggle();


    // =====================================
    // 10. NOTIFICATION BADGE
    // =====================================

    function updateNotificationCount(count) {
        if (!notificationCount) return;

        notificationCount.textContent = count;

        if (count > 0) {
            notificationCount.classList.remove("hidden");
        } else {
            notificationCount.classList.add("hidden");
        }
    }


    // =====================================
    // 11. EMPTY NOTIFICATION MESSAGE
    // =====================================

    function showEmptyNotifications() {
        if (!notificationList) return;

        notificationList.replaceChildren();

        const empty = document.createElement("div");
        empty.className = "notification-empty";
        empty.textContent = "✨ You're all caught up!";

        notificationList.appendChild(empty);
    }


    // =====================================
    // 12. FORMAT NOTIFICATION TIME
    // =====================================

    function formatNotificationTime(value) {
        if (!value) return "";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return value;
        }

        return date.toLocaleString("en-IN", {
            day: "numeric",
            month: "short",
            hour: "numeric",
            minute: "2-digit"
        });
    }


    // =====================================
    // 13. MARK NOTIFICATION AS READ
    // =====================================

    async function markNotificationRead(id) {
        try {
            const response = await fetch(
                `/api/notifications/mark-read/${encodeURIComponent(id)}`,
                {
                    method: "POST",
                    headers: {
                        "Accept": "application/json"
                    }
                }
            );

            if (!response.ok) {
                throw new Error("Could not mark notification as read.");
            }

        } catch (error) {
            console.error("Mark notification read error:", error);
        }
    }


    // =====================================
    // 14. DISPLAY NOTIFICATIONS
    // =====================================

    function displayNotifications(notifications) {
        if (!notificationList) return;

        notificationList.replaceChildren();

        if (notifications.length === 0) {
            showEmptyNotifications();
            return;
        }

        notifications.forEach(function (notification) {
            const item = document.createElement("a");

            item.href = notification.link || "/dashboard";
            item.className = "notification-item";

            if (!notification.is_read) {
                item.classList.add("unread");
            }

            const icon = document.createElement("div");
            icon.className = "notification-icon";

            const type = notification.notification_type || "";

            if (type.includes("overdue")) {
                icon.textContent = "!";
                item.classList.add("overdue");
            } else if (type.includes("due")) {
                icon.textContent = "◷";
                item.classList.add("due-today");
            } else if (type.includes("budget")) {
                icon.textContent = "₹";
            } else if (type.includes("income")) {
                icon.textContent = "↗";
            } else if (type.includes("expense")) {
                icon.textContent = "↘";
            } else {
                icon.textContent = "🔔";
            }

            const text = document.createElement("div");
            text.className = "notification-text";

            const title = document.createElement("div");
            title.className = "notification-task";
            title.textContent = notification.title || "Notification";

            const message = document.createElement("div");
            message.className = "notification-message";
            message.textContent = notification.message || "";

            const time = document.createElement("div");
            time.className = "notification-time";
            time.textContent = formatNotificationTime(
                notification.created_at
            );

            text.appendChild(title);
            text.appendChild(message);
            text.appendChild(time);

            item.appendChild(icon);
            item.appendChild(text);

            item.addEventListener("click", function () {
                if (!notification.is_read) {
                    markNotificationRead(notification.id);
                }
            });

            notificationList.appendChild(item);
        });
    }


    // =====================================
    // 15. LOAD NOTIFICATIONS FROM FLASK
    // =====================================

    async function loadNotifications() {
        if (!notificationList || notificationRequestRunning) return;

        notificationRequestRunning = true;

        try {
            const response = await fetch("/api/notifications", {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error(
                    "Notification request failed: " + response.status
                );
            }

            const data = await response.json();

            const notifications = Array.isArray(data.notifications)
                ? data.notifications
                : [];

            updateNotificationCount(
                Number(data.unread_count) || 0
            );

            // Find the newest notification ID.
            const newestId = notifications.reduce(
                function (maximum, notification) {
                    return Math.max(
                        maximum,
                        Number(notification.id) || 0
                    );
                },
                0
            );

            // Do not play sound on the first page load.
            // Play it only when a newer notification arrives later.
            if (firstNotificationLoad) {
                if (newestId > latestNotificationId) {
                    latestNotificationId = newestId;
                    localStorage.setItem(
                        LAST_ID_KEY,
                        String(latestNotificationId)
                    );
                }

                firstNotificationLoad = false;

            } else if (newestId > latestNotificationId) {
                latestNotificationId = newestId;

                localStorage.setItem(
                    LAST_ID_KEY,
                    String(latestNotificationId)
                );

                playBellSound();
            }

            displayNotifications(notifications);

        } catch (error) {
            console.error("Notifications error:", error);

            notificationList.textContent =
                "Unable to load notifications. Please try again.";

        } finally {
            notificationRequestRunning = false;
        }
    }


    // =====================================
    // 16. OPEN NOTIFICATION PANEL
    // =====================================

    function closeNotificationPanel() {
        if (!notificationPanel) return;

        notificationPanel.classList.remove("show");
        notificationPanel.setAttribute("aria-hidden", "true");

        if (notificationButton) {
            notificationButton.setAttribute("aria-expanded", "false");
        }
    }

    if (
        notificationButton &&
        notificationPanel &&
        notificationList &&
        notificationButton.dataset.notificationReady !== "true"
    ) {
        notificationButton.dataset.notificationReady = "true";

        loadNotifications();

        notificationButton.addEventListener("click", function (event) {
            event.preventDefault();
            event.stopPropagation();

            const isOpen = notificationPanel.classList.contains("show");

            if (isOpen) {
                closeNotificationPanel();
            } else {
                notificationPanel.classList.add("show");
                notificationPanel.setAttribute("aria-hidden", "false");
                notificationButton.setAttribute("aria-expanded", "true");

                loadNotifications();
            }
        });
    }


    // =====================================
    // 17. CLOSE BUTTON
    // =====================================

    if (
        notificationClose &&
        notificationClose.dataset.closeReady !== "true"
    ) {
        notificationClose.dataset.closeReady = "true";

        notificationClose.addEventListener("click", function (event) {
            event.preventDefault();
            event.stopPropagation();
            closeNotificationPanel();
        });
    }


    // =====================================
    // 18. CLOSE WHEN CLICKING OUTSIDE
    // =====================================

    if (
        notificationPanel &&
        document.body.dataset.notificationOutsideReady !== "true"
    ) {
        document.body.dataset.notificationOutsideReady = "true";

        notificationPanel.addEventListener("click", function (event) {
            event.stopPropagation();
        });

        if (notificationButton) {
            notificationButton.addEventListener("click", function (event) {
                event.stopPropagation();
            });
        }

        document.addEventListener("click", function () {
            closeNotificationPanel();
        });
    }


    // =====================================
    // 19. CLOSE WITH ESCAPE
    // =====================================

    if (
        notificationPanel &&
        document.body.dataset.notificationEscapeReady !== "true"
    ) {
        document.body.dataset.notificationEscapeReady = "true";

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                closeNotificationPanel();
            }
        });
    }


    // =====================================
    // 20. CHECK FOR NEW NOTIFICATIONS
    // =====================================

    if (
        notificationList &&
        !window.spendoraNotificationPollingStarted
    ) {
        window.spendoraNotificationPollingStarted = true;

        // Check for new notifications every 20 seconds.
        window.setInterval(loadNotifications, 20000);
    }
}


// =====================================
// INITIALISE WHEN PAGE IS READY
// =====================================

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        initialiseSpendora,
        { once: true }
    );
} else {
    initialiseSpendora();
}
