(() => {
    const ROLE_ORDER = ["TECHNICIAN", "MANAGER", "CEO"];
    const ROLE_LABELS = {
        TECHNICIAN: "Technicien",
        MANAGER: "Manager",
        CEO: "CEO",
    };
    const MEASUREMENTS_PAGE_SIZE = 15;

    const state = {
        refrigeratorCode: "",
        range: "all",
        auth: { authenticated: false, username: null, role: null, initial: null },
        openIncident: null,
        selectedIncidentId: null,
        durationTimer: null,
        refreshTimer: null,
        simTimer: null,
        tempChart: null,
        humidityChart: null,
        miniTempChart: null,
        miniChartVisible: true,
        lastChartData: null,
        lastMeasurementId: null,
        modeSimulation: false,
        allMeasurementsDesc: [],
        measurementsPage: 1,
    };

    const RANGE_LABELS = {
        all: "Tout",
        "1h": "1 h",
        "6h": "6 h",
        "24h": "24 h",
        "7d": "7 jours",
        "30d": "30 jours",
    };

    function getActivePage() {
        const mainEl = document.querySelector("main[data-active-page]");
        return mainEl ? mainEl.getAttribute("data-active-page") : "suivi";
    }

    function isDarkTheme() {
        return document.documentElement.getAttribute("data-theme") === "dark";
    }

    function applyTheme(theme) {
        if (theme === "dark") {
            document.documentElement.setAttribute("data-theme", "dark");
        } else {
            document.documentElement.removeAttribute("data-theme");
        }
        try {
            localStorage.setItem("coldchain-theme", theme);
        } catch (e) {}
        const toggleBtn = document.getElementById("theme-toggle-btn");
        if (toggleBtn) {
            toggleBtn.textContent = theme === "dark" ? "Thème clair" : "Thème sombre";
        }
        if (getActivePage() !== "archivage" && state.lastChartData) {
            renderCharts(state.lastChartData);
        }
    }

    function getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) {
            return decodeURIComponent(parts.pop().split(";").shift());
        }
        return "";
    }

    async function apiFetch(url, options = {}) {
        const config = {
            credentials: "same-origin",
            headers: {
                Accept: "application/json",
                ...(options.headers || {}),
            },
            ...options,
        };
        if (config.method && config.method.toUpperCase() !== "GET") {
            config.headers["X-CSRFToken"] = getCookie("csrftoken");
            if (!config.headers["Content-Type"]) {
                config.headers["Content-Type"] = "application/json";
            }
        }
        const response = await fetch(url, config);
        const contentType = response.headers.get("Content-Type") || "";
        const data = contentType.includes("application/json")
            ? await response.json()
            : null;
        if (!response.ok) {
            const detail = extractErrorMessage(data) || `Erreur HTTP ${response.status}`;
            throw new Error(detail);
        }
        return data;
    }

    function extractErrorMessage(data) {
        if (!data) return "";
        if (typeof data.detail === "string") return data.detail;
        const firstKey = Object.keys(data)[0];
        if (!firstKey) return "";
        const val = data[firstKey];
        if (Array.isArray(val) && val.length > 0) return String(val[0]);
        return String(val);
    }

    function showFeedback(message, isError = false) {
        const box = document.getElementById("global-feedback");
        box.textContent = message;
        box.className = `feedback ${isError ? "feedback-error" : "feedback-ok"}`;
        window.clearTimeout(box._hideTimer);
        box._hideTimer = window.setTimeout(() => {
            box.classList.add("hidden");
        }, 5000);
    }

    function formatDate(isoString) {
        if (!isoString) return "--";
        const date = new Date(isoString);
        if (Number.isNaN(date.getTime())) return isoString;
        return date.toLocaleString("fr-FR", {
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
        });
    }

    function formatDuration(totalSeconds) {
        if (totalSeconds === null || totalSeconds === undefined) return "--";
        const sec = Math.max(0, Math.floor(totalSeconds));
        const days = Math.floor(sec / 86400);
        const hours = Math.floor((sec % 86400) / 3600);
        const mins = Math.floor((sec % 3600) / 60);
        const secs = sec % 60;
        const pad = (n) => String(n).padStart(2, "0");
        if (days > 0) {
            return `${days}j ${pad(hours)}:${pad(mins)}:${pad(secs)}`;
        }
        return `${pad(hours)}:${pad(mins)}:${pad(secs)}`;
    }

    function formatElapsedText(seconds) {
        if (seconds === null || seconds === undefined) return "--";
        const sec = Math.max(0, Math.floor(seconds));
        if (sec < 60) return `il y a ${sec} s`;
        const mins = Math.floor(sec / 60);
        if (mins < 60) return `il y a ${mins} min`;
        const hours = Math.floor(mins / 60);
        if (hours < 24) return `il y a ${hours} h ${mins % 60} min`;
        const days = Math.floor(hours / 24);
        return `il y a ${days} j ${hours % 24} h`;
    }

    function buildAckMatrix(acks) {
        const byRole = {};
        (acks || []).forEach((ack) => {
            if (!byRole[ack.role_at_ack]) {
                byRole[ack.role_at_ack] = ack;
            }
        });
        const count = ROLE_ORDER.filter((r) => Boolean(byRole[r])).length;
        return { byRole, count, ratioText: `${count}/3` };
    }

    function updateAuthUI() {
        const statusText = document.getElementById("auth-status-text");
        const initialEl = document.getElementById("auth-user-initial");
        const commentForm = document.getElementById("comment-form");
        const commentHint = document.getElementById("comment-auth-hint");
        const detailCommentForm = document.getElementById("detail-comment-form");

        if (state.auth.authenticated) {
            statusText.textContent = `${state.auth.username} (${state.auth.role})`;
            if (initialEl) {
                initialEl.textContent =
                    state.auth.initial || state.auth.username.charAt(0).toUpperCase();
            }
            commentForm.classList.remove("hidden");
            commentHint.classList.add("hidden");
            if (state.selectedIncidentId) {
                detailCommentForm.classList.remove("hidden");
            }
            updateAckFormState();
        }
    }

    function updateAckFormState() {
        const ackForm = document.getElementById("ack-form");
        const ackHint = document.getElementById("ack-auth-hint");
        const ackBtn = document.getElementById("ack-submit-btn");
        if (!state.auth.authenticated || !state.openIncident) {
            ackForm.classList.add("hidden");
            return;
        }
        const { byRole } = buildAckMatrix(state.openIncident.acknowledgments);
        const myRole = state.auth.role;
        const myRoleLabel = ROLE_LABELS[myRole] || myRole;
        if (byRole[myRole]) {
            ackForm.classList.add("hidden");
            ackHint.textContent = `Accusé déjà enregistré pour votre rôle (${myRoleLabel}).`;
            ackHint.classList.remove("hidden");
        } else {
            ackHint.classList.add("hidden");
            ackForm.classList.remove("hidden");
            if (ackBtn) {
                ackBtn.textContent = `Confirmer (${myRoleLabel})`;
            }
        }
    }

    function populateRefrigerators(refrigerators, selected) {
        const select = document.getElementById("refrigerator-select");
        select.innerHTML = "";
        if (!refrigerators || refrigerators.length === 0) {
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "Aucun réfrigérateur";
            select.appendChild(opt);
            state.refrigeratorCode = "";
            return;
        }
        refrigerators.forEach((fridge) => {
            const opt = document.createElement("option");
            opt.value = fridge.code;
            opt.textContent = `${fridge.code} — ${fridge.name}`;
            select.appendChild(opt);
        });
        const currentCode = selected ? selected.code : refrigerators[0].code;
        state.refrigeratorCode = currentCode;
        select.value = currentCode;
    }

    function updateSimulationAndStatusBadges(data) {
        state.modeSimulation = Boolean(data.mode_simulation);
        const simBanner = document.getElementById("simulation-banner");
        const simBadge = document.getElementById("badge-simulation");
        const offlineBadge = document.getElementById("badge-sensor-offline");
        const receivedBadge = document.getElementById("badge-reading-received");
        const heroMode = document.getElementById("hero-mode-badge");
        const archiveMode = document.getElementById("archive-mode-badge");
        const heroSensor = document.getElementById("hero-sensor-status");

        simBanner.classList.toggle("hidden", !state.modeSimulation);
        simBadge.classList.toggle("hidden", !state.modeSimulation);
        offlineBadge.classList.toggle("hidden", !data.is_offline);

        [heroMode, archiveMode].forEach((badgeEl) => {
            if (!badgeEl) return;
            if (state.modeSimulation) {
                badgeEl.textContent = "Mode Simulation";
                badgeEl.className = "badge badge-warn";
            } else {
                badgeEl.textContent = "Mode Réel";
                badgeEl.className = "badge badge-info";
            }
        });

        if (heroSensor) {
            if (!data.latest_measurement) {
                heroSensor.textContent = "Capteur physique non connecté (aucune mesure)";
                heroSensor.className = "badge badge-neutral";
            } else if (data.is_offline) {
                heroSensor.textContent = `Capteur physique non connecté (${formatElapsedText(data.seconds_since_last)})`;
                heroSensor.className = "badge badge-alert";
            } else {
                heroSensor.textContent = `Capteur connecté (${formatElapsedText(data.seconds_since_last)})`;
                heroSensor.className = "badge badge-ok";
            }
        }

        const latestId = data.latest_measurement ? data.latest_measurement.id : null;
        if (latestId !== null && state.lastMeasurementId !== null && latestId !== state.lastMeasurementId) {
            receivedBadge.classList.remove("hidden");
            window.clearTimeout(receivedBadge._hideTimer);
            receivedBadge._hideTimer = window.setTimeout(() => {
                receivedBadge.classList.add("hidden");
            }, 6000);
        }
        if (latestId !== null) {
            state.lastMeasurementId = latestId;
        }

        syncSimulationTimer();
    }

    function updateKPIs(data) {
        const fridge = data.refrigerator;
        const latest = data.latest_measurement;

        const tempVal = document.getElementById("kpi-temp-value");
        const tempBadge = document.getElementById("kpi-temp-badge");
        const tempRange = document.getElementById("kpi-temp-range");
        const tempElapsed = document.getElementById("kpi-temp-elapsed");
        const tempStaleNote = document.getElementById("kpi-temp-stale-note");
        const humVal = document.getElementById("kpi-humidity-value");
        const humMeta = document.getElementById("kpi-humidity-meta");
        const sensorUid = document.getElementById("kpi-sensor-uid");
        const fridgeName = document.getElementById("kpi-fridge-name");
        const statusBadge = document.getElementById("kpi-status-badge");
        const statusLabel = document.getElementById("kpi-status-label");
        const lastDate = document.getElementById("kpi-last-date");
        const sensorNotice = document.getElementById("kpi-sensor-notice");

        if (fridge) {
            tempRange.textContent = `Plage autorisée : ${fridge.min_temp.toFixed(1)} °C – ${fridge.max_temp.toFixed(1)} °C`;
            fridgeName.textContent = `Réfrigérateur : ${fridge.code} (${fridge.name})`;
        } else {
            tempRange.textContent = "Plage autorisée : --";
            fridgeName.textContent = "Réfrigérateur : aucun";
        }

        if (latest) {
            const elapsed = formatElapsedText(data.seconds_since_last);
            const dateStr = formatDate(latest.recorded_at);
            tempVal.textContent = `${latest.temperature.toFixed(1)} °C`;
            humVal.textContent = `${latest.humidity.toFixed(1)} %`;
            sensorUid.textContent = latest.sensor_uid ? `Capteur ${latest.sensor_uid}` : "Capteur --";
            humMeta.textContent = `Relevé du ${dateStr} (${elapsed})`;
            lastDate.textContent = `Dernier relevé : ${dateStr} (${elapsed})`;
            tempElapsed.textContent = `Mesure du ${dateStr} (${elapsed})`;

            if (data.is_offline) {
                tempStaleNote.classList.remove("hidden");
                tempStaleNote.textContent = state.modeSimulation
                    ? `Donnée simulée ancienne (${elapsed}).`
                    : `Donnée historique (${elapsed}) — capteur physique non connecté.`;
            } else {
                tempStaleNote.classList.add("hidden");
            }

            if (latest.in_range) {
                tempBadge.textContent = "Conforme";
                tempBadge.className = "badge badge-ok";
            } else {
                tempBadge.textContent = "Hors plage";
                tempBadge.className = "badge badge-alert";
            }
        } else {
            tempVal.textContent = "-- °C";
            humVal.textContent = "-- %";
            sensorUid.textContent = "Capteur non connecté";
            humMeta.textContent = "Aucune mesure reçue";
            lastDate.textContent = "Dernière mesure : aucune";
            tempElapsed.textContent = "Capteur physique non connecté";
            tempStaleNote.classList.add("hidden");
            tempBadge.textContent = "Aucune donnée";
            tempBadge.className = "badge badge-neutral";
        }

        if (!latest) {
            statusBadge.textContent = "NO_DATA";
            statusBadge.className = "badge badge-neutral";
            statusLabel.textContent = "Capteur non connecté";
            sensorNotice.textContent = "Aucune mesure enregistrée en base.";
        } else if (data.status === "ALERT") {
            statusBadge.textContent = "ALERT";
            statusBadge.className = "badge badge-alert";
            statusLabel.textContent = "Alerte active";
            sensorNotice.textContent = data.is_offline
                ? "Capteur physique non connecté (délai dépassé)."
                : "Capteur actif — température hors plage.";
        } else if (data.is_offline) {
            statusBadge.textContent = "HORS LIGNE";
            statusBadge.className = "badge badge-warn";
            statusLabel.textContent = "Capteur hors ligne";
            sensorNotice.textContent = "Dernier relevé trop ancien (> 2 périodes).";
        } else {
            statusBadge.textContent = "NORMAL";
            statusBadge.className = "badge badge-ok";
            statusLabel.textContent = "Conforme";
            sensorNotice.textContent = "Capteur actif — surveillance nominale.";
        }

        // Prévision IA à +15 minutes
        const predBadge = document.getElementById("kpi-prediction-badge");
        const predVal = document.getElementById("kpi-prediction-value");
        const predMeta = document.getElementById("kpi-prediction-meta");
        const predStatus = data.prediction_15m_status;
        const currentOutOfRange = latest && !latest.in_range;

        if (data.prediction_15m === null || data.prediction_15m === undefined || predStatus === "UNAVAILABLE") {
            predBadge.textContent = "Indisponible";
            predBadge.className = "badge badge-neutral";
            predVal.textContent = "Prévision indisponible";
            predMeta.textContent = currentOutOfRange
                ? "Température réelle déjà hors plage — données insuffisantes pour l'IA"
                : "Données ou modèle insuffisants pour prédire";
        } else if (predStatus === "OUT_OF_RANGE") {
            predBadge.textContent = "Hors plage";
            predBadge.className = "badge badge-alert";
            predVal.textContent = `${Number(data.prediction_15m).toFixed(1)} °C`;
            predMeta.textContent = currentOutOfRange
                ? "Température réelle déjà hors plage — risque persistant à +15 min"
                : "Dérive hors plage (2–8 °C) prévue à +15 min";
        } else {
            predBadge.textContent = "Dans la plage";
            predBadge.className = "badge badge-ok";
            predVal.textContent = `${Number(data.prediction_15m).toFixed(1)} °C`;
            predMeta.textContent = currentOutOfRange
                ? "Température réelle déjà hors plage — retour progressif prévu"
                : "Prévision conforme (2–8 °C) à +15 min";
        }
    }

    function renderMiniTempChart(chartData) {
        const container = document.getElementById("temp-mini-chart");
        if (!container || typeof echarts === "undefined") {
            return;
        }
        container.classList.toggle("hidden", !state.miniChartVisible);
        if (!state.miniChartVisible) {
            return;
        }
        if (!state.miniTempChart) {
            state.miniTempChart = echarts.init(container);
            window.addEventListener("resize", () => state.miniTempChart && state.miniTempChart.resize());
        }
        const temps = chartData && chartData.temperatures ? chartData.temperatures.slice(-20) : [];
        state.miniTempChart.setOption(
            {
                animation: false,
                grid: { left: 4, right: 4, top: 6, bottom: 6 },
                xAxis: { type: "category", show: false, data: temps.map((_, i) => i) },
                yAxis: { type: "value", show: false, scale: true },
                tooltip: { trigger: "axis" },
                series: [
                    {
                        type: "line",
                        data: temps,
                        smooth: true,
                        showSymbol: false,
                        lineStyle: { width: 2, color: isDarkTheme() ? "#38bdf8" : "#0b4f7a" },
                        areaStyle: { opacity: 0.14 },
                    },
                ],
            },
            true
        );
        state.miniTempChart.resize();
    }

    function renderHistoryList(ulElement, items, emptyMessage, formatter) {
        ulElement.innerHTML = "";
        if (!items || items.length === 0) {
            const li = document.createElement("li");
            li.className = "muted-text";
            li.textContent = emptyMessage;
            ulElement.appendChild(li);
            return;
        }
        items.forEach((item) => {
            const li = document.createElement("li");
            const meta = document.createElement("span");
            meta.className = "history-meta";
            const body = document.createElement("span");
            const formatted = formatter(item);
            meta.textContent = formatted.meta;
            body.textContent = formatted.body;
            li.appendChild(meta);
            li.appendChild(body);
            ulElement.appendChild(li);
        });
    }

    function renderRoleAckList(ulElement, acks) {
        const { byRole } = buildAckMatrix(acks);
        ulElement.innerHTML = "";
        ROLE_ORDER.forEach((role) => {
            const ack = byRole[role];
            const li = document.createElement("li");
            const meta = document.createElement("span");
            meta.className = "history-meta";
            const body = document.createElement("span");
            const label = ROLE_LABELS[role] || role;
            if (ack) {
                meta.textContent = `${label} • ${ack.username} • ${formatDate(ack.acknowledged_at)}`;
                body.textContent = ack.note || "Confirmé";
            } else {
                meta.textContent = label;
                body.textContent = "En attente";
            }
            li.appendChild(meta);
            li.appendChild(body);
            ulElement.appendChild(li);
        });
    }

    function startDynamicDurationTimer(incident) {
        window.clearInterval(state.durationTimer);
        const durationEl = document.getElementById("inc-duration");
        if (!incident || incident.status !== "OPEN") {
            durationEl.textContent = "--:--:--";
            return;
        }
        const openedMs = new Date(incident.opened_at).getTime();
        const updateClock = () => {
            const seconds = Number.isNaN(openedMs)
                ? incident.duration_seconds
                : Math.max(0, Math.floor((Date.now() - openedMs) / 1000));
            durationEl.textContent = formatDuration(seconds);
        };
        updateClock();
        state.durationTimer = window.setInterval(updateClock, 1000);
    }

    function renderOpenIncident(incident, latestMeasurement = null) {
        state.openIncident = incident;
        const card = document.getElementById("incident-card");
        const badge = document.getElementById("incident-status-badge");
        const emptyBanner = document.getElementById("no-open-incident");
        const panel = document.getElementById("open-incident-panel");

        if (!incident) {
            card.classList.remove("incident-card-alert");
            if (!latestMeasurement) {
                card.classList.add("incident-card-ok");
                card.classList.remove("incident-card-warn");
                badge.textContent = "Aucun incident ouvert";
                badge.className = "badge badge-neutral";
                emptyBanner.className = "empty-banner";
                emptyBanner.textContent =
                    "Aucun incident ouvert. Aucune mesure n'est actuellement disponible pour ce réfrigérateur.";
            } else if (latestMeasurement.in_range) {
                card.classList.add("incident-card-ok");
                card.classList.remove("incident-card-warn");
                badge.textContent = "Aucun incident ouvert";
                badge.className = "badge badge-ok";
                emptyBanner.className = "empty-banner empty-banner-ok";
                emptyBanner.textContent =
                    "Aucun incident ouvert pour ce réfrigérateur. La température est dans la plage conforme (2–8 °C).";
            } else {
                card.classList.remove("incident-card-ok");
                card.classList.add("incident-card-warn");
                badge.textContent = "Aucun incident ouvert";
                badge.className = "badge badge-warn";
                emptyBanner.className = "empty-banner empty-banner-warn";
                emptyBanner.textContent =
                    "Aucun incident ouvert actuellement. Attention : la dernière température enregistrée est hors de la plage autorisée (2–8 °C).";
            }
            panel.classList.add("hidden");
            startDynamicDurationTimer(null);
            updateAckFormState();
            return;
        }

        card.classList.remove("incident-card-ok", "incident-card-warn");
        card.classList.add("incident-card-alert");
        const { ratioText } = buildAckMatrix(incident.acknowledgments);
        badge.textContent = `Incident #${incident.id} — Ouvert (ACK ${ratioText})`;
        badge.className = "badge badge-alert";
        emptyBanner.classList.add("hidden");
        panel.classList.remove("hidden");

        document.getElementById("inc-id").textContent = `#${incident.id}`;
        const anomalyLabel =
            incident.severity === "LOW_TEMP" ? "T° basse (< min)" : "T° élevée (> max)";
        document.getElementById("inc-severity").textContent =
            `${anomalyLabel} • ${incident.temporal_severity || "Moins de 5 h"}`;
        document.getElementById("inc-opened-at").textContent = formatDate(incident.opened_at);
        document.getElementById("inc-status").textContent = incident.is_acknowledged
            ? `${incident.status} (${ratioText} ACK)`
            : incident.status;
        document.getElementById("inc-min-temp").textContent = `${incident.min_temp_observed.toFixed(1)} °C`;
        document.getElementById("inc-max-temp").textContent = `${incident.max_temp_observed.toFixed(1)} °C`;
        document.getElementById("inc-count").textContent = String(incident.out_of_range_count);
        document.getElementById("inc-ack-ratio").textContent = ratioText;

        startDynamicDurationTimer(incident);
        updateAckFormState();
        renderRoleAckList(document.getElementById("ack-list"), incident.acknowledgments);

        renderHistoryList(
            document.getElementById("comment-list"),
            incident.comments,
            "Aucun commentaire enregistré.",
            (comment) => ({
                meta: `${comment.username} (${ROLE_LABELS[comment.author_role] || comment.author_role}) • ${formatDate(comment.created_at)}`,
                body: comment.content,
            })
        );
    }

    function updateVisibleStats(chartData, startIdx = 0, endIdx = null) {
        const timestamps = (chartData && chartData.timestamps) || [];
        const temps = (chartData && chartData.temperatures) || [];
        const periodEl = document.getElementById("stat-visible-period");
        const countEl = document.getElementById("stat-visible-count");
        const minEl = document.getElementById("stat-visible-min");
        const avgEl = document.getElementById("stat-visible-avg");
        const maxEl = document.getElementById("stat-visible-max");

        if (temps.length === 0) {
            periodEl.textContent = "--";
            countEl.textContent = "0";
            minEl.textContent = "-- °C";
            avgEl.textContent = "-- °C";
            maxEl.textContent = "-- °C";
            return;
        }

        const safeStart = Math.max(0, Math.min(temps.length - 1, Math.floor(startIdx)));
        const rawEnd = endIdx === null || endIdx === undefined ? temps.length - 1 : Math.floor(endIdx);
        const safeEnd = Math.max(safeStart, Math.min(temps.length - 1, rawEnd));

        const sliceTemps = temps.slice(safeStart, safeEnd + 1);
        const minVal = Math.min(...sliceTemps);
        const maxVal = Math.max(...sliceTemps);
        const avgVal = sliceTemps.reduce((acc, v) => acc + v, 0) / sliceTemps.length;

        periodEl.textContent = `${formatDate(timestamps[safeStart])} → ${formatDate(timestamps[safeEnd])}`;
        countEl.textContent = String(sliceTemps.length);
        minEl.textContent = `${minVal.toFixed(1)} °C`;
        avgEl.textContent = `${avgVal.toFixed(1)} °C`;
        maxEl.textContent = `${maxVal.toFixed(1)} °C`;
    }

    function renderCharts(chartData) {
        state.lastChartData = chartData;
        renderMiniTempChart(chartData);

        const emptyBox = document.getElementById("charts-empty");
        const periodLabel = document.getElementById("chart-period-label");
        periodLabel.textContent = `Période : ${RANGE_LABELS[state.range] || state.range} (molette, sélection ou curseur pour zoomer)`;

        const hasData = chartData && chartData.timestamps && chartData.timestamps.length > 0;
        emptyBox.classList.toggle("hidden", hasData);
        updateVisibleStats(chartData, 0, hasData ? chartData.temperatures.length - 1 : 0);

        if (typeof echarts === "undefined") {
            return;
        }

        const tempContainer = document.getElementById("temp-chart");
        const humContainer = document.getElementById("humidity-chart");
        if (!state.tempChart) {
            state.tempChart = echarts.init(tempContainer);
            window.addEventListener("resize", () => state.tempChart && state.tempChart.resize());
            state.tempChart.on("datazoom", () => {
                if (!state.lastChartData || !state.lastChartData.temperatures.length) return;
                const opt = state.tempChart.getOption();
                const dz = (opt.dataZoom && opt.dataZoom[0]) || {};
                const total = state.lastChartData.temperatures.length;
                let sIdx = 0;
                let eIdx = total - 1;
                if (typeof dz.startValue === "number") {
                    sIdx = dz.startValue;
                } else if (typeof dz.start === "number") {
                    sIdx = Math.floor((dz.start / 100) * (total - 1));
                }
                if (typeof dz.endValue === "number") {
                    eIdx = dz.endValue;
                } else if (typeof dz.end === "number") {
                    eIdx = Math.ceil((dz.end / 100) * (total - 1));
                }
                updateVisibleStats(state.lastChartData, sIdx, eIdx);
            });
        }
        if (!state.humidityChart) {
            state.humidityChart = echarts.init(humContainer);
            window.addEventListener("resize", () => state.humidityChart && state.humidityChart.resize());
        }

        const dark = isDarkTheme();
        const axisTextColor = dark ? "#cbd5e1" : "#334155";
        const splitLineColor = dark ? "#2a3a52" : "#e2e8f0";
        const labels = hasData ? chartData.timestamps.map((ts) => formatDate(ts)) : [];
        const temps = hasData ? chartData.temperatures : [];
        const hums = hasData ? chartData.humidities : [];
        const minTemp = chartData.min_temp !== null ? chartData.min_temp : 2.0;
        const maxTemp = chartData.max_temp !== null ? chartData.max_temp : 8.0;

        const commonToolbox = {
            feature: {
                dataZoom: {
                    yAxisIndex: "none",
                    title: { zoom: "Sélectionner zone", back: "Annuler zoom" },
                },
                restore: { title: "Réinitialiser" },
                saveAsImage: { title: "PNG" },
            },
        };

        state.tempChart.setOption(
            {
                tooltip: { trigger: "axis" },
                legend: { data: ["Température (°C)"], left: 10, textStyle: { color: axisTextColor } },
                toolbox: commonToolbox,
                grid: { left: 52, right: 24, top: 44, bottom: 72 },
                xAxis: { type: "category", data: labels, axisLabel: { color: axisTextColor } },
                yAxis: {
                    type: "value",
                    name: "°C",
                    nameTextStyle: { color: axisTextColor },
                    axisLabel: { color: axisTextColor },
                    splitLine: { lineStyle: { color: splitLineColor } },
                    scale: true,
                },
                dataZoom: [
                    { type: "inside", start: 0, end: 100 },
                    { type: "slider", start: 0, end: 100, bottom: 10 },
                ],
                series: [
                    {
                        name: "Température (°C)",
                        type: "line",
                        data: temps,
                        smooth: false,
                        symbolSize: 7,
                        itemStyle: { color: dark ? "#38bdf8" : "#0b4f7a" },
                        markLine: {
                            silent: true,
                            lineStyle: { type: "dashed", color: "#dc2626" },
                            data: [
                                { yAxis: minTemp, name: "Min" },
                                { yAxis: maxTemp, name: "Max" },
                            ],
                        },
                        markArea: {
                            silent: true,
                            itemStyle: { color: "rgba(22, 163, 74, 0.13)" },
                            data: [[{ yAxis: minTemp }, { yAxis: maxTemp }]],
                        },
                    },
                ],
            },
            true
        );

        state.humidityChart.setOption(
            {
                tooltip: { trigger: "axis" },
                legend: { data: ["Humidité (%)"], left: 10, textStyle: { color: axisTextColor } },
                toolbox: commonToolbox,
                grid: { left: 52, right: 24, top: 44, bottom: 72 },
                xAxis: { type: "category", data: labels, axisLabel: { color: axisTextColor } },
                yAxis: {
                    type: "value",
                    name: "%",
                    nameTextStyle: { color: axisTextColor },
                    axisLabel: { color: axisTextColor },
                    splitLine: { lineStyle: { color: splitLineColor } },
                    min: 0,
                    max: 100,
                },
                dataZoom: [
                    { type: "inside", start: 0, end: 100 },
                    { type: "slider", start: 0, end: 100, bottom: 10 },
                ],
                series: [
                    {
                        name: "Humidité (%)",
                        type: "line",
                        data: hums,
                        smooth: false,
                        symbolSize: 7,
                        itemStyle: { color: "#0284c7" },
                    },
                ],
            },
            true
        );
    }

    function renderMeasurementsPage() {
        const tbody = document.getElementById("measurements-table-body");
        const countLabel = document.getElementById("measurements-count-label");
        const prevBtn = document.getElementById("meas-prev-btn");
        const nextBtn = document.getElementById("meas-next-btn");
        const pageLabel = document.getElementById("meas-page-label");

        const total = state.allMeasurementsDesc.length;
        const totalPages = Math.max(1, Math.ceil(total / MEASUREMENTS_PAGE_SIZE));
        state.measurementsPage = Math.max(1, Math.min(totalPages, state.measurementsPage));

        countLabel.textContent = `${total} mesure${total > 1 ? "s" : ""}`;
        if (pageLabel) {
            pageLabel.textContent = `Page ${state.measurementsPage} / ${totalPages}`;
        }
        if (prevBtn) prevBtn.disabled = state.measurementsPage <= 1;
        if (nextBtn) nextBtn.disabled = state.measurementsPage >= totalPages;

        const start = (state.measurementsPage - 1) * MEASUREMENTS_PAGE_SIZE;
        const pageRows = state.allMeasurementsDesc.slice(start, start + MEASUREMENTS_PAGE_SIZE);

        tbody.innerHTML = "";
        if (pageRows.length === 0) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 6;
            td.className = "empty-cell";
            td.textContent = "Aucune mesure enregistrée sur cette période.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }

        pageRows.forEach((m) => {
            const tr = document.createElement("tr");
            const values = [
                formatDate(m.recorded_at),
                m.refrigerator_code || "--",
                m.sensor_uid || "--",
                `${m.temperature.toFixed(1)} °C`,
                `${m.humidity.toFixed(1)} %`,
                m.source || "REAL",
            ];
            values.forEach((val, idx) => {
                const td = document.createElement("td");
                if (idx === 5) {
                    const badge = document.createElement("span");
                    badge.textContent = val;
                    badge.className = val === "SIMULATION" ? "badge badge-warn" : "badge badge-info";
                    td.appendChild(badge);
                } else {
                    td.textContent = val;
                }
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    }

    function renderMeasurementsTable(measurements) {
        state.allMeasurementsDesc = [...(measurements || [])].reverse();
        renderMeasurementsPage();
    }

    function renderIncidentsTable(incidentsData) {
        const archiveMode = document.getElementById("archive-mode-badge");
        if (archiveMode && incidentsData.active_source) {
            const isSim = incidentsData.active_source === "SIMULATION";
            archiveMode.textContent = isSim ? "Mode Simulation" : "Mode Réel";
            archiveMode.className = isSim ? "badge badge-warn" : "badge badge-info";
        }

        const openCountEl = document.getElementById("archive-open-count");
        const closedCountEl = document.getElementById("archive-closed-count");
        const displayedCountEl = document.getElementById("archive-displayed-count");
        if (openCountEl) openCountEl.textContent = String(incidentsData.open_count || 0);
        if (closedCountEl) closedCountEl.textContent = String(incidentsData.closed_count || 0);

        const incidents = incidentsData.results || [];
        if (displayedCountEl) displayedCountEl.textContent = String(incidents.length);

        const tbody = document.getElementById("incidents-table-body");
        tbody.innerHTML = "";

        if (incidents.length === 0) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 9;
            td.className = "empty-cell";
            td.textContent = "Aucun incident enregistré.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }

        incidents.forEach((inc) => {
            const tr = document.createElement("tr");
            const { ratioText } = buildAckMatrix(inc.acknowledgments);

            const cells = [
                `#${inc.id}`,
                inc.source || "REAL",
                formatDate(inc.opened_at),
                inc.closed_at ? formatDate(inc.closed_at) : "--",
                formatDuration(inc.duration_seconds),
                inc.status,
                inc.temporal_severity || "Moins de 5 h",
                ratioText,
            ];

            cells.forEach((val, idx) => {
                const td = document.createElement("td");
                if (idx === 1) {
                    const span = document.createElement("span");
                    span.textContent = val;
                    span.className = val === "SIMULATION" ? "badge badge-warn" : "badge badge-info";
                    td.appendChild(span);
                } else if (idx === 5) {
                    const span = document.createElement("span");
                    span.textContent = val;
                    span.className =
                        val === "OPEN"
                            ? "badge badge-alert"
                            : val === "CLOSED"
                            ? "badge badge-ok"
                            : "badge badge-neutral";
                    td.appendChild(span);
                } else if (idx === 6) {
                    const span = document.createElement("span");
                    span.textContent = val;
                    span.className = val === "Gravité élevée" ? "badge badge-alert" : "badge badge-neutral";
                    td.appendChild(span);
                } else {
                    td.textContent = val;
                }
                tr.appendChild(td);
            });

            const actionTd = document.createElement("td");
            const actionWrap = document.createElement("div");
            actionWrap.className = "button-row";

            const detailsBtn = document.createElement("button");
            detailsBtn.type = "button";
            detailsBtn.className = "btn btn-outline btn-sm";
            detailsBtn.textContent = "Détails";
            detailsBtn.addEventListener("click", () => showIncidentDetail(inc));
            actionWrap.appendChild(detailsBtn);

            if (inc.status === "CLOSED") {
                const archiveBtn = document.createElement("button");
                archiveBtn.type = "button";
                archiveBtn.className = "btn btn-secondary btn-sm";
                archiveBtn.textContent = "Archiver";
                archiveBtn.disabled = !state.auth.authenticated;
                archiveBtn.addEventListener("click", () => archiveIncident(inc.id));
                actionWrap.appendChild(archiveBtn);
            }

            actionTd.appendChild(actionWrap);
            tr.appendChild(actionTd);
            tbody.appendChild(tr);

            if (state.selectedIncidentId === inc.id) {
                showIncidentDetail(inc);
            }
        });
    }

    function showIncidentDetail(inc) {
        state.selectedIncidentId = inc.id;
        const box = document.getElementById("selected-incident-detail");
        box.classList.remove("hidden");
        document.getElementById("detail-incident-title").textContent =
            `Incident #${inc.id} (${inc.refrigerator_code} — ${inc.status})`;

        document.getElementById("detail-opened-at").textContent = formatDate(inc.opened_at);
        document.getElementById("detail-closed-at").textContent = inc.closed_at
            ? formatDate(inc.closed_at)
            : "En cours";
        document.getElementById("detail-duration").textContent = formatDuration(inc.duration_seconds);
        document.getElementById("detail-minmax").textContent =
            `${inc.min_temp_observed.toFixed(1)} °C / ${inc.max_temp_observed.toFixed(1)} °C`;

        const { ratioText } = buildAckMatrix(inc.acknowledgments);
        document.getElementById("detail-ack-ratio").textContent = ratioText;

        const detailCommentForm = document.getElementById("detail-comment-form");
        detailCommentForm.classList.toggle("hidden", !state.auth.authenticated);

        renderRoleAckList(document.getElementById("detail-ack-list"), inc.acknowledgments);
        renderHistoryList(
            document.getElementById("detail-comment-list"),
            inc.comments,
            "Aucun commentaire.",
            (comment) => ({
                meta: `${comment.username} (${ROLE_LABELS[comment.author_role] || comment.author_role}) • ${formatDate(comment.created_at)}`,
                body: comment.content,
            })
        );
        renderHistoryList(
            document.getElementById("detail-notification-list"),
            inc.notifications,
            "Aucune notification enregistrée.",
            (notif) => ({
                meta: `${notif.notification_type} • ${ROLE_LABELS[notif.recipient_role] || notif.recipient_role} • ${notif.channel} • ${notif.delivery_status} • ${formatDate(notif.attempted_at)}`,
                body: notif.error_detail
                    ? `Erreur : ${notif.error_detail}`
                    : `Destinataire : ${notif.recipient_address}`,
            })
        );
    }

    function updateCsvLink() {
        const params = new URLSearchParams();
        if (state.refrigeratorCode) {
            params.set("refrigerator", state.refrigeratorCode);
        }
        params.set("range", state.range);
        document.getElementById("export-csv-btn").href =
            `/api/measurements/export/csv/?${params.toString()}`;
    }

    function syncSimulationTimer() {
        if (state.modeSimulation && getActivePage() !== "archivage") {
            if (!state.simTimer) {
                state.simTimer = window.setInterval(async () => {
                    try {
                        await apiFetch("/api/simulation/tick/", {
                            method: "POST",
                            body: JSON.stringify({ refrigerator: state.refrigeratorCode }),
                        });
                        await loadDashboard();
                    } catch (err) {}
                }, 20200);
            }
        } else if (state.simTimer) {
            window.clearInterval(state.simTimer);
            state.simTimer = null;
        }
    }

    async function loadDashboard() {
        const params = new URLSearchParams();
        if (state.refrigeratorCode) {
            params.set("refrigerator", state.refrigeratorCode);
        }
        params.set("range", state.range);

        const dashData = await apiFetch(`/api/dashboard/?${params.toString()}`);
        populateRefrigerators(dashData.refrigerators, dashData.refrigerator);
        updateSimulationAndStatusBadges(dashData);
        updateKPIs(dashData);
        renderOpenIncident(dashData.open_incident, dashData.latest_measurement);
        updateCsvLink();

        const measParams = new URLSearchParams();
        if (state.refrigeratorCode) {
            measParams.set("refrigerator", state.refrigeratorCode);
        }
        measParams.set("range", state.range);
        measParams.set("order", "asc");
        measParams.set("limit", "500");

        const measData = await apiFetch(`/api/measurements/?${measParams.toString()}`);
        renderCharts(measData.chart);
        renderMeasurementsTable(measData.results);

        await loadIncidents();
    }

    async function reloadActivePage() {
        if (getActivePage() === "archivage") {
            await loadIncidents();
        } else {
            await loadDashboard();
        }
    }

    async function loadIncidents() {
        const params = new URLSearchParams();
        if (state.refrigeratorCode) {
            params.set("refrigerator", state.refrigeratorCode);
        }
        const statusFilter = document.getElementById("incident-status-filter").value;
        if (statusFilter) {
            params.set("status", statusFilter);
        }
        const data = await apiFetch(`/api/incidents/?${params.toString()}`);
        renderIncidentsTable(data);
    }

    async function loadAuth() {
        state.auth = await apiFetch("/api/auth/me/");
        updateAuthUI();
    }

    async function archiveIncident(incidentId) {
        try {
            await apiFetch(`/api/incidents/${incidentId}/archive/`, {
                method: "POST",
                body: JSON.stringify({}),
            });
            showFeedback(`Incident #${incidentId} archivé avec succès.`);
            await reloadActivePage();
        } catch (err) {
            showFeedback(err.message, true);
        }
    }

    function exportChartPng(chartInstance, filename) {
        if (!chartInstance) {
            showFeedback("Graphique indisponible pour l'export PNG.", true);
            return;
        }
        const dataUrl = chartInstance.getDataURL({
            type: "png",
            pixelRatio: 2,
            backgroundColor: isDarkTheme() ? "#162133" : "#ffffff",
        });
        const link = document.createElement("a");
        link.href = dataUrl;
        link.download = filename;
        link.click();
    }

    function resetChartsZoom() {
        [state.tempChart, state.humidityChart].forEach((chart) => {
            if (chart) {
                chart.dispatchAction({ type: "dataZoom", start: 0, end: 100 });
            }
        });
        if (state.lastChartData) {
            const len = state.lastChartData.temperatures ? state.lastChartData.temperatures.length : 0;
            updateVisibleStats(state.lastChartData, 0, Math.max(0, len - 1));
        }
    }

    function bindEvents() {
        document.getElementById("refrigerator-select").addEventListener("change", (e) => {
            state.refrigeratorCode = e.target.value;
            state.measurementsPage = 1;
            state.selectedIncidentId = null;
            document.getElementById("selected-incident-detail").classList.add("hidden");
            loadDashboard().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("range-select").addEventListener("change", (e) => {
            state.range = e.target.value;
            state.measurementsPage = 1;
            loadDashboard().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("refresh-btn").addEventListener("click", () => {
            reloadActivePage().catch((err) => showFeedback(err.message, true));
        });

        const themeToggleBtn = document.getElementById("theme-toggle-btn");
        if (themeToggleBtn) {
            themeToggleBtn.addEventListener("click", () => {
                applyTheme(isDarkTheme() ? "light" : "dark");
            });
        }

        const miniToggleBtn = document.getElementById("toggle-mini-chart-btn");
        if (miniToggleBtn) {
            miniToggleBtn.addEventListener("click", () => {
                state.miniChartVisible = !state.miniChartVisible;
                miniToggleBtn.textContent = state.miniChartVisible
                    ? "Masquer mini-courbe"
                    : "Afficher mini-courbe";
                renderMiniTempChart(state.lastChartData);
            });
        }

        const resetZoomBtn = document.getElementById("reset-chart-zoom-btn");
        if (resetZoomBtn) {
            resetZoomBtn.addEventListener("click", resetChartsZoom);
        }

        const prevBtn = document.getElementById("meas-prev-btn");
        const nextBtn = document.getElementById("meas-next-btn");
        if (prevBtn) {
            prevBtn.addEventListener("click", () => {
                state.measurementsPage = Math.max(1, state.measurementsPage - 1);
                renderMeasurementsPage();
            });
        }
        if (nextBtn) {
            nextBtn.addEventListener("click", () => {
                state.measurementsPage += 1;
                renderMeasurementsPage();
            });
        }

        document.getElementById("incident-status-filter").addEventListener("change", () => {
            loadIncidents().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("close-detail-btn").addEventListener("click", () => {
            state.selectedIncidentId = null;
            document.getElementById("selected-incident-detail").classList.add("hidden");
        });

        document.getElementById("export-png-temp-btn").addEventListener("click", () => {
            const code = state.refrigeratorCode || "cold_chain";
            exportChartPng(state.tempChart, `temperature_${code}.png`);
        });
        document.getElementById("export-png-hum-btn").addEventListener("click", () => {
            const code = state.refrigeratorCode || "cold_chain";
            exportChartPng(state.humidityChart, `humidity_${code}.png`);
        });

        document.getElementById("logout-btn").addEventListener("click", async () => {
            try {
                await apiFetch("/api/auth/logout/", { method: "POST", body: JSON.stringify({}) });
                window.location.href = "/login/";
            } catch (err) {
                showFeedback(err.message, true);
            }
        });

        document.getElementById("ack-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            if (!state.openIncident) return;
            const noteInput = document.getElementById("ack-note-input");
            try {
                await apiFetch(`/api/incidents/${state.openIncident.id}/ack/`, {
                    method: "POST",
                    body: JSON.stringify({ note: noteInput.value.trim() }),
                });
                noteInput.value = "";
                showFeedback("ACK enregistré (l'incident reste ouvert jusqu'à résolution).");
                await loadDashboard();
            } catch (err) {
                showFeedback(err.message, true);
            }
        });

        document.getElementById("comment-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            if (!state.openIncident) return;
            const contentInput = document.getElementById("comment-content-input");
            try {
                await apiFetch(`/api/incidents/${state.openIncident.id}/comment/`, {
                    method: "POST",
                    body: JSON.stringify({ content: contentInput.value.trim() }),
                });
                contentInput.value = "";
                showFeedback("Commentaire ajouté.");
                await loadDashboard();
            } catch (err) {
                showFeedback(err.message, true);
            }
        });

        document.getElementById("detail-comment-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            if (!state.selectedIncidentId) return;
            const input = document.getElementById("detail-comment-input");
            try {
                await apiFetch(`/api/incidents/${state.selectedIncidentId}/comment/`, {
                    method: "POST",
                    body: JSON.stringify({ content: input.value.trim() }),
                });
                input.value = "";
                showFeedback("Commentaire ajouté.");
                await reloadActivePage();
            } catch (err) {
                showFeedback(err.message, true);
            }
        });
    }

    document.addEventListener("DOMContentLoaded", async () => {
        applyTheme(isDarkTheme() ? "dark" : "light");
        const queryInc = new URLSearchParams(window.location.search).get("incident");
        if (queryInc && /^\d+$/.test(queryInc)) {
            state.selectedIncidentId = Number(queryInc);
        }
        bindEvents();
        try {
            await loadAuth();
            await reloadActivePage();
        } catch (err) {
            showFeedback(err.message, true);
        }
        if (getActivePage() !== "archivage") {
            state.refreshTimer = window.setInterval(() => {
                loadDashboard().catch(() => {});
            }, 15000);
        }
    });
})();
