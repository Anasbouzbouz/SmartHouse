// Initialiser le visage
const face = new AmiNasFace("face");

let aiEnabled = true;



// Etat reel des equipements
const devices = {
    light: false,
    door: null,
    ac: false,
    security: false,
    security_available: false,
    intrusion: false,
    alarm_silenced: false
};

const deviceLabels = {
    light: ["Éteinte", "Allumée"],
    door: ["Fermée", "Ouverte"],
    ac: ["Éteinte", "Allumée"],
    security: ["Désactivée", "Activée"]
};


const pendingDevices = new Set();
let deviceRevision = 0;
let polling = false;
let manualSpeaking = false;
let remoteManualSpeaking = false;

async function manualRequest(url, options) {
    manualSpeaking = true;
    if (aiEnabled) updateFace("talking", "Alumo vous répond...");
    try {
        const response = await fetch(url, options);
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "Erreur serveur");
        const outcome = document.getElementById("execution-result");
        if (outcome) outcome.textContent = result.spoken ? "Confirmation vocale terminée" : "Action traitée — audio indisponible";
        return result;
    } finally {
        manualSpeaking = false;
        try {
            const status = await fetch("/status", {cache: "no-store"}).then(r => r.json());
            if (aiEnabled) updateFace(status.state, status.state === "sleep" ? "Dites ALUMO pour me réveiller" : "En attente de commande");
        } catch (error) { console.error(error); }
    }
}


function applyDevices(result) {
    deviceRevision++;
    Object.assign(devices, result);
    renderDevices();
}

// Actualiser les boutons
function renderDevices() {

    document.querySelectorAll(".device").forEach(button => {

        const name = button.dataset.device;

        if (!(name in devices)) {
            return;
        }

        const enabled = devices[name];

        button.classList.toggle(
            "active",
            enabled === true
        );

        const label = button.querySelector(".device-state");

        if (name === "security" && !devices.security_available) {
            label.textContent = "Indisponible";
            button.disabled = true;
            return;
        }

        button.disabled = pendingDevices.has(name);
        if (name === "security" && devices.intrusion && !devices.alarm_silenced) {
            label.textContent = "Présence détectée";
            return;
        }
        label.textContent = enabled === null
            ? "Inconnue"
            : deviceLabels[name][enabled ? 1 : 0];
    });
}


// Recuperer les etats depuis le Raspberry Pi
async function loadDevices() {

    const revision = deviceRevision;
    const response = await fetch("/api/devices", {cache: "no-store"});

    if (!response.ok) {
        throw new Error("Erreur serveur");
    }

    const result = await response.json();

    if (revision === deviceRevision && !pendingDevices.size) {
        applyDevices(result);
    }
}


// Controle manuel reel
document.querySelectorAll(".device").forEach(button => {

    button.addEventListener("click", async () => {

        const name = button.dataset.device;

        if (manualSpeaking || pendingDevices.size || (name === "security" && !devices.security_available)) {
            return;
        }

        pendingDevices.add(name);
        deviceRevision++;
        button.disabled = true;

        try {

            const enabled = devices[name] !== true;

            const result = await manualRequest(
                `/api/device/${name}`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        enabled: enabled
                    })
                }
            );


            applyDevices(result);

            console.log("Commande executee :", name);

        } catch (error) {

            console.error(error);

            alert("Impossible de commander cet équipement.");

        } finally {

            pendingDevices.delete(name);
            renderDevices();
        }
    });
});


// Synchronisation initiale
loadDevices().catch(error => {
    console.error("Erreur de synchronisation :", error);
});


// Gerer les changements du visage
function updateFace(state, message) {

    face.setState(state);

    document.getElementById("state-text").textContent =
        message;
}


// Bouton arret / redemarrage IA
const aiButton = document.getElementById("ai-toggle");


aiButton.addEventListener("click", async () => {

    aiButton.disabled = true;

    const aiStatus = document.getElementById("ai-status");

    try {

        const route = aiEnabled
            ? "/api/ai/stop"
            : "/api/ai/start";

        // Envoyer la demande au Raspberry Pi
        const response = await fetch(route, {
            method: "POST"
        });

        if (!response.ok) {
            throw new Error("Erreur serveur");
        }

        const result = await response.json();

        // Recuperer le veritable etat du serveur
        aiEnabled = result.ai_enabled;

        if (!aiEnabled) {

            await stopMicrophone();

            document.getElementById("start").disabled = true;

            updateFace(
                "disabled",
                "Assistant désactivé"
            );

            aiStatus.textContent = "IA désactivée";

            aiButton.textContent = "Redémarrer le modèle IA";

            aiButton.className = "primary";

        } else {

            document.getElementById("start").disabled = false;

            updateFace(
                "waiting",
                "Microphone en attente"
            );

            aiStatus.textContent = "IA disponible";

            aiButton.textContent = "Arrêter le modèle IA";

            aiButton.className = "danger";
            await startMicrophone();
        }

    } catch (error) {

        aiStatus.textContent =
            "Erreur de communication avec le serveur";

        console.error(error);

    } finally {

        aiButton.disabled = false;
    }
});



// Observer le statut du microphone
const microphoneStatus = document.getElementById("status");

const observer = new MutationObserver(() => {

    if (!aiEnabled) {
        return;
    }

    const status = microphoneStatus.textContent;

    if (status.includes("connecté au Raspberry Pi")) {

        updateFace("sleep", "Dites ALUMO pour me réveiller");

    } else if (
        status.includes("arrêté") ||
        status.includes("déconnecté")
    ) {

        updateFace("sleep", "Microphone en attente");

    } else if (status.includes("Erreur")) {

        updateFace("error", "Erreur microphone");
    }
});

observer.observe(microphoneStatus, {
    childList: true,
    characterData: true,
    subtree: true
});

async function refreshDashboard() {
    if (polling) return;
    polling = true;
    try {
        const results = await Promise.allSettled([
            loadDevices(),
            fetch("/api/sensors", {cache: "no-store"}).then(async response => {
                if (!response.ok) throw new Error("Capteurs indisponibles");
                const data = await response.json();
                const info = document.getElementById("dht-info");
                if (info) {
                    info.hidden = data.dht_ok !== false;
                    info.textContent = data.dht_last_valid
                        ? "Dernières valeurs connues du " + new Date(data.dht_last_valid).toLocaleString("fr-FR") + " · DHT22 indisponible"
                        : "DHT22 indisponible";
                }
                document.getElementById("temperature").textContent =
                    Number.isFinite(data.temperature) ? data.temperature.toFixed(1) + " °C" : "-- °C";
                document.getElementById("humidity").textContent =
                    Number.isFinite(data.humidity) ? data.humidity.toFixed(1) + " %" : "-- %";
            })
        ]);
        if (results[1].status === "rejected") {
            const info = document.getElementById("dht-info");
            if (info) info.hidden = true;
            document.getElementById("temperature").textContent = "-- °C";
            document.getElementById("humidity").textContent = "-- %";
        }
        document.querySelector(".connection").textContent =
            results[0].status === "fulfilled" ? "● Connecté" : "● Déconnecté";
    } finally {
        polling = false;
    }
}
refreshDashboard();
setInterval(refreshDashboard, 3000);

for (const name of ["temperature", "humidity"]) {
    const card = document.getElementById(name)?.closest(".sensor");
    if (!card) continue;
    card.style.cursor = "pointer";
    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.setAttribute("aria-label", "Annoncer " + name);
    const announce = async () => {
        if (manualSpeaking || pendingDevices.size) return;
        try {
            const result = await manualRequest(`/api/measure/${name}`, {method: "POST"});
            const value = result.response?.value;
            if (Number.isFinite(value)) document.getElementById(name).textContent = value.toFixed(1) + (name === "temperature" ? " °C" : " %");
        } catch (error) { console.error(error); alert("Mesure indisponible."); }
    };
    card.addEventListener("click", announce);
    card.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); announce(); }
    });
}

// Synchroniser les annonces lancees depuis une autre page.
let statusPolling = false;
setInterval(async () => {
    if (statusPolling) return;
    statusPolling = true;
    try {
        const response = await fetch("/status", {cache: "no-store"});
        if (!response.ok) return;
        const data = await response.json();
        const wasBusy = remoteManualSpeaking;
        remoteManualSpeaking = !!data.manual_busy;
        if (!manualSpeaking && aiEnabled && (remoteManualSpeaking || wasBusy)) {
            updateFace(data.state, remoteManualSpeaking ? "Alumo vous répond..." : (data.state === "sleep" ? "Dites ALUMO pour me réveiller" : "En attente de commande"));
        }
    } catch (error) { console.error(error); }
    finally { statusPolling = false; }
}, 300);
// ==========================================
// ALERTE VISUELLE DE SECURITE
const securityAlert = document.createElement("section");
securityAlert.id = "security-alert";
securityAlert.setAttribute("role", "alert");
securityAlert.style.cssText = `
    display: none; background: #450a0a; border: 2px solid #ef4444;
    border-radius: 16px; padding: 20px; margin: 15px 0; color: #fecaca;
`;

securityAlert.innerHTML = `
    <h2 style="color: #f87171;">🚨 ALERTE DE SÉCURITÉ</h2>
    <p id="alert-presence">Présence détectée dans la zone protégée.</p>
    <p id="alert-distance"></p>
    <p id="alert-buzzer" style="font-weight: 600;"></p>
    <button id="silence-buzzer" type="button" style="width:100%;padding:12px;margin:10px 0;border:1px solid #fca5a5;border-radius:10px;color:white;background:#991b1b;font-weight:600;">
        Ignorer l’alerte
    </button>
    <p>Ignorer l’alerte coupe le buzzer. La sécurité reste activée.</p>
    <p id="alert-action-error" style="color:#fecaca;" aria-live="polite"></p>
`;
document.querySelector(".header").after(securityAlert);

const silenceButton = document.getElementById("silence-buzzer");
const alertError = document.getElementById("alert-action-error");
let securityPolling = false;
let silencingBuzzer = false;
let securityRevision = 0;

function renderSecurityAlert(status) {
    if (!status.enabled || !status.intrusion || status.alarm_silenced) {
        securityAlert.style.display = "none";
        return;
    }
    securityAlert.style.display = "block";
    document.getElementById("alert-presence").textContent =
        status.presence === false ? "Intrusion détectée précédemment. Zone actuellement libre."
        : status.presence === null ? "Intrusion détectée. Distance indisponible."
        : "Présence détectée dans la zone protégée.";
    document.getElementById("alert-distance").textContent =
        Number.isFinite(status.distance) ? "Distance actuelle : " + status.distance.toFixed(1) + " cm"
        : "Distance indisponible";
    const indicator = document.getElementById("alert-buzzer");
    indicator.textContent = status.buzzer_active
        ? "● Alarme sonore active" : "● Buzzer coupé — sécurité active";
    indicator.style.color = status.buzzer_active ? "#f87171" : "#86efac";
    silenceButton.disabled = silencingBuzzer || !status.buzzer_active;
    silenceButton.textContent = silencingBuzzer ? "Arrêt en cours..." : "Ignorer l’alerte";
}

async function refreshSecurityAlert() {
    if (securityPolling || silencingBuzzer) return;
    securityPolling = true;
    const revision = securityRevision;
    try {
        const response = await fetch("/api/security", {cache: "no-store"});
        if (!response.ok) return;
        const status = await response.json();
        if (revision === securityRevision && !silencingBuzzer) renderSecurityAlert(status);
    } catch (error) {
        console.error("Erreur surveillance :", error);
    } finally {
        securityPolling = false;
    }
}

silenceButton.addEventListener("click", async () => {
    if (silencingBuzzer) return;
    silencingBuzzer = true;
    securityRevision++;
    silenceButton.disabled = true;
    silenceButton.textContent = "Arrêt en cours...";
    alertError.textContent = "";
    try {
        const response = await fetch("/api/security/silence", {method: "POST"});
        const status = await response.json();
        if (!response.ok) throw new Error(status.error || "Erreur serveur");
        silencingBuzzer = false;
        renderSecurityAlert(status);
        applyDevices({security: status.enabled, intrusion: status.intrusion,
            alarm_silenced: status.alarm_silenced, buzzer: status.buzzer_active});
        loadDevices().catch(console.error);
    } catch (error) {
        alertError.textContent = error.message;
        silenceButton.disabled = false;
        silenceButton.textContent = "Ignorer l’alerte";
    } finally {
        silencingBuzzer = false;
        refreshSecurityAlert();
    }
});

refreshSecurityAlert();
setInterval(refreshSecurityAlert, 500);

