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
    intrusion: false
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
        if (name === "security" && devices.intrusion) {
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

        if (pendingDevices.size || (name === "security" && !devices.security_available)) {
            return;
        }

        pendingDevices.add(name);
        deviceRevision++;
        button.disabled = true;

        try {

            const enabled = devices[name] !== true;

            const response = await fetch(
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

            if (!response.ok) {
                throw new Error("Commande non executee");
            }

            const result = await response.json();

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

        updateFace("waiting", "Je vous écoute...");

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
                document.getElementById("temperature").textContent =
                    Number.isFinite(data.temperature) ? data.temperature.toFixed(1) + " °C" : "-- °C";
                document.getElementById("humidity").textContent =
                    Number.isFinite(data.humidity) ? data.humidity.toFixed(1) + " %" : "-- %";
            })
        ]);
        if (results[1].status === "rejected") {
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
