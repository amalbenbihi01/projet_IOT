(() => {
    const state = {
        refrigeratorCode: "",
        range: "all",
        auth: { authenticated: false, username: null, role: null },
        openIncident: null,
        selectedIncidentId: null,
        durationTimer: null,
        refreshTimer: null,
        tempChart: null,
        humidityChart: null,
    };

    const RANGE_LABELS = {
        all: "Tout l'historique",
        "1h": "Dernière heure",
        "24h": "Dernières 24 h",
        "7d": "7 derniers jours",
        "30d": "30 derniers jours",
    };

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

    function updateAuthUI() {
        const statusText = document.getElementById("auth-status-text");
        const loginBtn = document.getElementById("open-login-btn");
        const logoutBtn = document.getElementById("logout-btn");
        const ackForm = document.getElementById("ack-form");
        const commentForm = document.getElementById("comment-form");
        const ackHint = document.getElementById("ack-auth-hint");
        const commentHint = document.getElementById("comment-auth-hint");
        const detailCommentForm = document.getElementById("detail-comment-form");

        if (state.auth.authenticated) {
            statusText.textContent = `${state.auth.username} (${state.auth.role})`;
            loginBtn.classList.add("hidden");
            logoutBtn.classList.remove("hidden");
            ackForm.classList.remove("hidden");
            commentForm.classList.remove("hidden");
            ackHint.classList.add("hidden");
            commentHint.classList.add("hidden");
            if (state.selectedIncidentId) {
                detailCommentForm.classList.remove("hidden");
            }
        } else {
            statusText.textContent = "Visiteur";
            loginBtn.classList.remove("hidden");
            logoutBtn.classList.add("hidden");
            ackForm.classList.add("hidden");
            commentForm.classList.add("hidden");
            ackHint.classList.remove("hidden");
            commentHint.classList.remove("hidden");
            detailCommentForm.classList.add("hidden");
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

    function updateKPIs(data) {
        const fridge = data.refrigerator;
        const latest = data.latest_measurement;

        const tempVal = document.getElementById("kpi-temp-value");
        const tempBadge = document.getElementById("kpi-temp-badge");
        const tempRange = document.getElementById("kpi-temp-range");
        const humVal = document.getElementById("kpi-humidity-value");
        const sensorUid = document.getElementById("kpi-sensor-uid");
        const fridgeName = document.getElementById("kpi-fridge-name");
        const statusBadge = document.getElementById("kpi-status-badge");
        const statusLabel = document.getElementById("kpi-status-label");
        const lastDate = document.getElementById("kpi-last-date");

        if (fridge) {
            tempRange.textContent = `Plage autorisée : ${fridge.min_temp.toFixed(1)} °C – ${fridge.max_temp.toFixed(1)} °C`;
            fridgeName.textContent = `Réfrigérateur : ${fridge.code} (${fridge.name})`;
        } else {
            tempRange.textContent = "Plage autorisée : --";
            fridgeName.textContent = "Réfrigérateur : aucun";
        }

        if (latest) {
            tempVal.textContent = `${latest.temperature.toFixed(1)} °C`;
            humVal.textContent = `${latest.humidity.toFixed(1)} %`;
            sensorUid.textContent = latest.sensor_uid ? `Capteur ${latest.sensor_uid}` : "Capteur --";
            lastDate.textContent = `Dernière mesure : ${formatDate(latest.recorded_at)}`;

            if (latest.in_range) {
                tempBadge.textContent = "Dans la plage";
                tempBadge.className = "badge badge-ok";
            } else {
                tempBadge.textContent = "Hors plage";
                tempBadge.className = "badge badge-alert";
            }
        } else {
            tempVal.textContent = "-- °C";
            humVal.textContent = "-- %";
            sensorUid.textContent = "Capteur --";
            lastDate.textContent = "Dernière mesure : aucune";
            tempBadge.textContent = "Aucune donnée";
            tempBadge.className = "badge badge-neutral";
        }

        statusBadge.textContent = data.status;
        if (data.status === "NORMAL") {
            statusBadge.className = "badge badge-ok";
            statusLabel.textContent = "Normal";
        } else if (data.status === "ALERT") {
            statusBadge.className = "badge badge-alert";
            statusLabel.textContent = "Alerte active";
        } else {
            statusBadge.className = "badge badge-neutral";
            statusLabel.textContent = "Aucune donnée";
        }

        // Prédiction IA à 15 minutes (neutre si null)
        const predBadge = document.getElementById("kpi-prediction-badge");
        const predVal = document.getElementById("kpi-prediction-value");
        const predMeta = document.getElementById("kpi-prediction-meta");
        if (data.prediction_15m === null || data.prediction_15m === undefined) {
            predBadge.textContent = "Indisponible";
            predBadge.className = "badge badge-neutral";
            predVal.textContent = "Non disponible";
            predMeta.textContent = "Prédiction IA (+15 min) non activée pour le moment";
        } else {
            predBadge.textContent = "Active";
            predBadge.className = "badge badge-ok";
            predVal.textContent = `${Number(data.prediction_15m).toFixed(1)} °C`;
            predMeta.textContent = "Estimation Random Forest à +15 min";
        }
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

    function renderOpenIncident(incident) {
        state.openIncident = incident;
        const badge = document.getElementById("incident-status-badge");
        const emptyBanner = document.getElementById("no-open-incident");
        const panel = document.getElementById("open-incident-panel");

        if (!incident) {
            badge.textContent = "Aucun incident ouvert";
            badge.className = "badge badge-ok";
            emptyBanner.classList.remove("hidden");
            panel.classList.add("hidden");
            startDynamicDurationTimer(null);
            return;
        }

        badge.textContent = incident.is_acknowledged
            ? `Incident #${incident.id} — Acquitté`
            : `Incident #${incident.id} — Ouvert`;
        badge.className = incident.is_acknowledged ? "badge badge-warn" : "badge badge-alert";
        emptyBanner.classList.add("hidden");
        panel.classList.remove("hidden");

        document.getElementById("inc-id").textContent = `#${incident.id}`;
        document.getElementById("inc-severity").textContent =
            incident.severity === "LOW_TEMP" ? "Température basse (< min)" : "Température élevée (> max)";
        document.getElementById("inc-status").textContent = incident.is_acknowledged
            ? `${incident.status} (ACK reçu)`
            : incident.status;
        document.getElementById("inc-min-temp").textContent = `${incident.min_temp_observed.toFixed(1)} °C`;
        document.getElementById("inc-max-temp").textContent = `${incident.max_temp_observed.toFixed(1)} °C`;
        document.getElementById("inc-trigger-temp").textContent = `${incident.trigger_temp.toFixed(1)} °C`;
        document.getElementById("inc-count").textContent = String(incident.out_of_range_count);

        startDynamicDurationTimer(incident);

        renderHistoryList(
            document.getElementById("ack-list"),
            incident.acknowledgments,
            "Aucun ACK enregistré.",
            (ack) => ({
                meta: `${ack.username} (${ack.role_at_ack}) • ${formatDate(ack.acknowledged_at)}`,
                body: ack.note || "Prise en charge sans note",
            })
        );

        renderHistoryList(
            document.getElementById("comment-list"),
            incident.comments,
            "Aucun commentaire enregistré.",
            (comment) => ({
                meta: `${comment.username} • ${formatDate(comment.created_at)}`,
                body: comment.content,
            })
        );
    }

    function renderCharts(chartData) {
        const emptyBox = document.getElementById("charts-empty");
        const periodLabel = document.getElementById("chart-period-label");
        periodLabel.textContent = `Période : ${RANGE_LABELS[state.range] || state.range} (molette ou curseur pour zoomer)`;

        const hasData = chartData && chartData.timestamps && chartData.timestamps.length > 0;
        emptyBox.classList.toggle("hidden", hasData);

        if (typeof echarts === "undefined") {
            return;
        }

        const tempContainer = document.getElementById("temp-chart");
        const humContainer = document.getElementById("humidity-chart");
        if (!state.tempChart) {
            state.tempChart = echarts.init(tempContainer);
            window.addEventListener("resize", () => state.tempChart && state.tempChart.resize());
        }
        if (!state.humidityChart) {
            state.humidityChart = echarts.init(humContainer);
            window.addEventListener("resize", () => state.humidityChart && state.humidityChart.resize());
        }

        const labels = hasData ? chartData.timestamps.map((ts) => formatDate(ts)) : [];
        const temps = hasData ? chartData.temperatures : [];
        const hums = hasData ? chartData.humidities : [];
        const minTemp = chartData.min_temp !== null ? chartData.min_temp : 2.0;
        const maxTemp = chartData.max_temp !== null ? chartData.max_temp : 8.0;

        state.tempChart.setOption(
            {
                tooltip: { trigger: "axis" },
                toolbox: {
                    feature: {
                        saveAsImage: { title: "PNG" },
                    },
                },
                grid: { left: 48, right: 24, top: 36, bottom: 68 },
                xAxis: { type: "category", data: labels },
                yAxis: {
                    type: "value",
                    name: "°C",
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
                        itemStyle: { color: "#0f5f8c" },
                        markLine: {
                            silent: true,
                            lineStyle: { type: "dashed", color: "#c0392b" },
                            data: [
                                { yAxis: minTemp, name: "Min" },
                                { yAxis: maxTemp, name: "Max" },
                            ],
                        },
                        markArea: {
                            silent: true,
                            itemStyle: { color: "rgba(21, 109, 63, 0.08)" },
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
                toolbox: {
                    feature: {
                        saveAsImage: { title: "PNG" },
                    },
                },
                grid: { left: 48, right: 24, top: 36, bottom: 68 },
                xAxis: { type: "category", data: labels },
                yAxis: {
                    type: "value",
                    name: "%",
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
                        itemStyle: { color: "#2563eb" },
                    },
                ],
            },
            true
        );
    }

    function renderMeasurementsTable(measurements) {
        const tbody = document.getElementById("measurements-table-body");
        const countLabel = document.getElementById("measurements-count-label");
        const rowsDesc = [...(measurements || [])].reverse();
        countLabel.textContent = `${rowsDesc.length} mesure${rowsDesc.length > 1 ? "s" : ""}`;

        tbody.innerHTML = "";
        if (rowsDesc.length === 0) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 5;
            td.className = "empty-cell";
            td.textContent = "Aucune mesure enregistrée sur cette période.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }

        rowsDesc.forEach((m) => {
            const tr = document.createElement("tr");
            const values = [
                formatDate(m.recorded_at),
                m.refrigerator_code || "--",
                m.sensor_uid || "--",
                `${m.temperature.toFixed(1)} °C`,
                `${m.humidity.toFixed(1)} %`,
            ];
            values.forEach((val) => {
                const td = document.createElement("td");
                td.textContent = val;
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    }

    function renderIncidentsTable(incidents) {
        const tbody = document.getElementById("incidents-table-body");
        tbody.innerHTML = "";

        if (!incidents || incidents.length === 0) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 8;
            td.className = "empty-cell";
            td.textContent = "Aucun incident enregistré.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }

        incidents.forEach((inc) => {
            const tr = document.createElement("tr");

            const cells = [
                `#${inc.id}`,
                inc.severity,
                inc.status,
                formatDate(inc.opened_at),
                formatDuration(inc.duration_seconds),
                `${inc.min_temp_observed.toFixed(1)} / ${inc.max_temp_observed.toFixed(1)} °C`,
                `${inc.acknowledgments.length} ACK / ${inc.comments.length} comm.`,
            ];

            cells.forEach((val, idx) => {
                const td = document.createElement("td");
                if (idx === 2) {
                    const span = document.createElement("span");
                    span.textContent = val;
                    span.className =
                        val === "OPEN"
                            ? "badge badge-alert"
                            : val === "CLOSED"
                            ? "badge badge-ok"
                            : "badge badge-neutral";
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
                archiveBtn.title = state.auth.authenticated
                    ? "Archiver cet incident fermé"
                    : "Connexion requise pour archiver";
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

        const detailCommentForm = document.getElementById("detail-comment-form");
        detailCommentForm.classList.toggle("hidden", !state.auth.authenticated);

        renderHistoryList(
            document.getElementById("detail-ack-list"),
            inc.acknowledgments,
            "Aucun ACK.",
            (ack) => ({
                meta: `${ack.username} (${ack.role_at_ack}) • ${formatDate(ack.acknowledged_at)}`,
                body: ack.note || "Prise en charge sans note",
            })
        );
        renderHistoryList(
            document.getElementById("detail-comment-list"),
            inc.comments,
            "Aucun commentaire.",
            (comment) => ({
                meta: `${comment.username} • ${formatDate(comment.created_at)}`,
                body: comment.content,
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

    async function loadDashboard() {
        const params = new URLSearchParams();
        if (state.refrigeratorCode) {
            params.set("refrigerator", state.refrigeratorCode);
        }
        params.set("range", state.range);

        const dashData = await apiFetch(`/api/dashboard/?${params.toString()}`);
        populateRefrigerators(dashData.refrigerators, dashData.refrigerator);
        updateKPIs(dashData);
        renderOpenIncident(dashData.open_incident);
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
        renderIncidentsTable(data.results);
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
            await loadDashboard();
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
            backgroundColor: "#ffffff",
        });
        const link = document.createElement("a");
        link.href = dataUrl;
        link.download = filename;
        link.click();
    }

    function bindEvents() {
        document.getElementById("refrigerator-select").addEventListener("change", (e) => {
            state.refrigeratorCode = e.target.value;
            state.selectedIncidentId = null;
            document.getElementById("selected-incident-detail").classList.add("hidden");
            loadDashboard().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("range-select").addEventListener("change", (e) => {
            state.range = e.target.value;
            loadDashboard().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("refresh-btn").addEventListener("click", () => {
            loadDashboard().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("incident-status-filter").addEventListener("change", () => {
            loadIncidents().catch((err) => showFeedback(err.message, true));
        });

        document.getElementById("close-detail-btn").addEventListener("click", () => {
            state.selectedIncidentId = null;
            document.getElementById("selected-incident-detail").classList.add("hidden");
        });

        // Export PNG
        document.getElementById("export-png-temp-btn").addEventListener("click", () => {
            const code = state.refrigeratorCode || "cold_chain";
            exportChartPng(state.tempChart, `temperature_${code}.png`);
        });
        document.getElementById("export-png-hum-btn").addEventListener("click", () => {
            const code = state.refrigeratorCode || "cold_chain";
            exportChartPng(state.humidityChart, `humidity_${code}.png`);
        });

        // Modale connexion
        const loginModal = document.getElementById("login-modal");
        const loginError = document.getElementById("login-error");
        document.getElementById("open-login-btn").addEventListener("click", () => {
            loginError.classList.add("hidden");
            loginModal.classList.remove("hidden");
            document.getElementById("login-username").focus();
        });
        document.getElementById("close-login-btn").addEventListener("click", () => {
            loginModal.classList.add("hidden");
        });

        document.getElementById("login-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            loginError.classList.add("hidden");
            const username = document.getElementById("login-username").value.trim();
            const password = document.getElementById("login-password").value;
            try {
                state.auth = await apiFetch("/api/auth/login/", {
                    method: "POST",
                    body: JSON.stringify({ username, password }),
                });
                document.getElementById("login-password").value = "";
                loginModal.classList.add("hidden");
                updateAuthUI();
                showFeedback(`Connecté en tant que ${state.auth.username}.`);
                await loadDashboard();
            } catch (err) {
                loginError.textContent = err.message;
                loginError.classList.remove("hidden");
            }
        });

        document.getElementById("logout-btn").addEventListener("click", async () => {
            try {
                await apiFetch("/api/auth/logout/", { method: "POST", body: JSON.stringify({}) });
                state.auth = { authenticated: false, username: null, role: null };
                updateAuthUI();
                showFeedback("Déconnexion réussie.");
                await loadDashboard();
            } catch (err) {
                showFeedback(err.message, true);
            }
        });

        // ACK incident actif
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

        // Commentaire incident actif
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

        // Commentaire incident sélectionné dans l'historique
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
                await loadDashboard();
            } catch (err) {
                showFeedback(err.message, true);
            }
        });
    }

    document.addEventListener("DOMContentLoaded", async () => {
        bindEvents();
        try {
            await loadAuth();
            await loadDashboard();
        } catch (err) {
            showFeedback(err.message, true);
        }
        state.refreshTimer = window.setInterval(() => {
            loadDashboard().catch(() => {});
        }, 15000);
    });
})();
