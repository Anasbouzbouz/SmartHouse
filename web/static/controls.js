
// Initialiser le visage
const face = new AmiNasFace("face");

let aiEnabled = true;

// Etat simule des equipements

// Etat reel des equipements
const devices = {
    light: false,
    door: null,
    ac: false,
    security: false
};

const deviceLabels = {
    light: ["Éteinte", "Allumée"],
    door: ["Fermée", "Ouverte"],
    ac: ["Éteinte", "Allumée"],
    security: ["Désactivée", "Activée"]
};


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

        if (name === "security") {
            label.textContent = "Indisponible";
            button.disabled = true;
            return;
        }

        label.textContent = enabled === null
            ? "Inconnue"
            : deviceLabels[name][enabled ? 1 : 0];
    });
}


// Recuperer les etats depuis le Raspberry Pi
async function loadDevices() {

    const response = await fetch("/api/devices");

    if (!response.ok) {
        throw new Error("Erreur serveur");
    }

    const result = await response.json();

    Object.assign(devices, result);

    renderDevices();
}


// Controle manuel reel
document.querySelectorAll(".device").forEach(button => {

    button.addEventListener("click", async () => {

        const name = button.dataset.device;

        if (name === "security") {
            return;
        }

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

            Object.assign(devices, result);

            renderDevices();

            console.log("Commande executee :", name);

        } catch (error) {

            console.error(error);

            alert("Impossible de commander cet équipement.");

        } finally {

            button.disabled = false;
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
