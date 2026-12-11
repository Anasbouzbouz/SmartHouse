
// Initialiser le visage
const face = new AmiNasFace("face");

let aiEnabled = true;

// Etat simule des equipements
const devices = {
    light: false,
    door: false,
    ac: false,
    security: false
};

const deviceLabels = {
    light: ["Éteinte", "Allumée"],
    door: ["Fermée", "Ouverte"],
    ac: ["Éteinte", "Allumée"],
    security: ["Désactivée", "Activée"]
};


// Controle manuel
document.querySelectorAll(".device").forEach(button => {

    button.addEventListener("click", () => {

        const name = button.dataset.device;

        devices[name] = !devices[name];

        button.classList.toggle(
            "active",
            devices[name]
        );

        button.querySelector(".device-state").textContent =
            deviceLabels[name][devices[name] ? 1 : 0];

        console.log("Simulation :", name, devices[name]);
    });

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

    aiEnabled = !aiEnabled;

    const aiStatus = document.getElementById("ai-status");

    if (!aiEnabled) {

        await stopMicrophone();

        document.getElementById("start").disabled = true;

        updateFace("disabled", "Assistant désactivé");

        aiStatus.textContent = "Arrêt local";

        aiButton.textContent = "Redémarrer le modèle IA";

        aiButton.className = "primary";

    } else {

        document.getElementById("start").disabled = false;

        updateFace("sleep", "Microphone en attente");

        aiStatus.textContent = "Disponible";

        aiButton.textContent = "Arrêter le modèle IA";

        aiButton.className = "danger";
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
