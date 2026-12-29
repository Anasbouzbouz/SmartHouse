let stream = null;
let audioContext = null;
let analyser = null;
let animationId = null;
let socket = null;
let processor = null;
let audioPaused = false;
let thinkingStart = 0;
let animationTimer = null;
let starting = false;
let stopping = false;
let generation = 0;

const statusText = document.getElementById("status");
const level = document.getElementById("level");
const startButton = document.getElementById("start");
const wakeButton = document.getElementById("manual-wake");
const wakeFeedback = document.getElementById("wake-feedback");
let wakeTimer = null;
let wakeState = "";

function refreshWakeButton() {
    const asleep = wakeState === "sleep";
    const canSleep = wakeState === "waiting" || wakeState === "listening";
    const showWake = asleep || !wakeState || wakeState === "disabled";
    wakeButton.textContent = showWake ? "Réveiller ALUMO" : "Mettre ALUMO en veille";
    wakeButton.className = showWake ? "primary" : "secondary";
    wakeButton.disabled = !((asleep || canSleep) && aiEnabled &&
        socket && socket.readyState === WebSocket.OPEN &&
        !manualSpeaking && !remoteManualSpeaking && !wakeTimer && !stopping);
}

function wakeStateChanged(state) {
    wakeState = state;
    if (!state || state === "sleep" || state === "awake" || state === "disabled") {
        clearTimeout(wakeTimer);
        wakeTimer = null;
        wakeFeedback.textContent = "";
    }
    refreshWakeButton();
}

wakeButton.addEventListener("click", () => {
    refreshWakeButton();
    if (wakeButton.disabled) return;
    wakeButton.disabled = true;
    const waking = wakeState === "sleep";
    wakeFeedback.textContent = waking ? "Réveil en cours…" : "Mise en veille…";
    wakeTimer = setTimeout(() => {
        wakeTimer = null;
        wakeFeedback.textContent = "Pas de réponse. Vérifiez la connexion et réessayez.";
        refreshWakeButton();
    }, 5000);
    socket.send(JSON.stringify({type: waking ? "manual_wake" : "manual_sleep"}));
});

const stopButton = document.getElementById("stop");


// ==========================================
// DEMARRER LE MICROPHONE
// ==========================================

async function startMicrophone() {

    // Eviter les demarrages multiples
    if (starting || stopping || stream ||
        audioContext || socket || !aiEnabled) {
        return;
    }

    starting = true;

    const currentGeneration = ++generation;

    startButton.disabled = true;

    try {

        // Capturer le microphone
        const newStream =
            await navigator.mediaDevices.getUserMedia({
                audio: {
                    channelCount: 1,
                    echoCancellation: true,
                    noiseSuppression: true
                }
            });

        // Verifier que l'IA est toujours active
        if (!aiEnabled || currentGeneration !== generation) {

            newStream.getTracks().forEach(track => track.stop());

            return;
        }

        stream = newStream;

        audioContext = new AudioContext();

        await audioContext.resume();

        if (currentGeneration !== generation || !aiEnabled) {
            return;
        }

        const source =
            audioContext.createMediaStreamSource(stream);

        // Analyse du niveau sonore
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 2048;

        source.connect(analyser);

        // Charger AudioWorklet
        await audioContext.audioWorklet.addModule(
            "/static/audio-processor.js"
        );

        if (currentGeneration !== generation || !aiEnabled) {
            return;
        }

        processor = new AudioWorkletNode(
            audioContext,
            "audio-processor"
        );

        // Connexion WebSocket securisee
        socket = new WebSocket(
            `wss://${window.location.host}/audio`
        );

        const currentSocket = socket;


        // ==================================
        // CONNEXION AU RASPBERRY PI
        // ==================================

        socket.onopen = () => {
            
            if (!aiEnabled || socket !== currentSocket) {
                return;
            }
            audioPaused = false;
            socket.send(JSON.stringify({
                type: "config",
                sample_rate: audioContext.sampleRate,
                resume_ack: true
            }));

            statusText.textContent =
                "Microphone connecté au Raspberry Pi";

            updateFace(
                "sleep",
                "Dites ALUMO pour me réveiller"
            );
        };


        // ==================================
        // RECEPTION DES MESSAGES DU SERVEUR
        // ==================================

        socket.onmessage = (event) => {

            if (!aiEnabled || socket !== currentSocket) {
                return;
            }

            const result = JSON.parse(event.data);
            if (result.type === "wake_refused") {
                clearTimeout(wakeTimer);
                wakeTimer = null;
                wakeStateChanged(result.state);
                wakeFeedback.textContent = "État actualisé. Réessayez si nécessaire.";
                return;
            }
            if (result.type === "state") wakeStateChanged(result.state);



            clearTimeout(animationTimer);


            // Reception des etats
            if (result.type === "state") {

                audioPaused = (
                        result.state === "awake" ||
                        result.state === "talking" ||
                        result.state === "thinking" ||
                        result.state === "disabled"
                    );
                if (result.state === "sleep") {
                    updateFace(
                        "sleep",
                        result.message || "Dites ALUMO pour me réveiller"
                    );

                } else if (result.state === "awake") {

                    updateFace(
                        "awake",
                        "À votre service."
                    );

                } else if (result.state === "listening") {

                    updateFace(
                        "listening",
                        "Je vous écoute..."
                    );

                } else if (result.state === "thinking") {

                    thinkingStart = performance.now();

                    updateFace(
                        "thinking",
                        "Analyse en cours..."
                    );

                } else if (result.state === "talking") {

                    updateFace(
                        "talking",
                        "Alumo vous répond..."
                    );

                } else if (result.state === "waiting") {

                    updateFace(
                        "waiting",
                        "En attente de commande"
                    );

                } else if (result.state === "disabled") {

                    updateFace(
                        "disabled",
                        "Assistant désactivé"
                    );
                }

                // Les anciens blocs audio arrivent avant cet accusé de réception.
                if (result.resume_audio && socket.readyState === WebSocket.OPEN) {
                    socket.send(JSON.stringify({type: "resume_audio"}));
                }
                return;
            }


            // ==================================
            // RESULTAT DE LA PREDICTION CNN
            // ==================================

            if (result.type === "prediction") {

                if (result.devices) applyDevices(result.devices);
                document.getElementById("command").textContent = result.command
                    ? result.command.replaceAll("_", " ") : "Commande non reconnue";
                document.getElementById("confidence").textContent =
                    "Confiance : " + (result.confidence * 100).toFixed(2) + " %";
                document.getElementById("latency").textContent =
                    "Latence : " + result.latency.toFixed(2) + " ms";
                const outcome = document.getElementById("execution-result");
                if (result.executed && result.response && typeof result.response === "object") {
                    const unit = result.response.type === "temperature" ? " °C" : " %";
                    outcome.textContent = "Mesure : " + result.response.value + unit;
                } else {
                    outcome.textContent = result.executed ? "Commande exécutée" : "Commande non exécutée";
                }
                updateFace(result.executed ? "success" : "error",
                    result.executed ? "Commande exécutée" : "Commande non exécutée");

            }
        };


        // ==================================
        // DECONNEXION WEBSOCKET
        // ==================================

        socket.onclose = async () => {

            if (socket !== currentSocket) {
                return;
            }

            await stopMicrophone();

            statusText.textContent =
                "Serveur déconnecté";
        };


        // ==================================
        // ENVOYER LES BLOCS AUDIO
        // ==================================

        processor.port.onmessage = (event) => {

            if (aiEnabled &&
                !audioPaused &&
                !manualSpeaking &&
                !remoteManualSpeaking &&
                socket === currentSocket &&
                socket.readyState === WebSocket.OPEN &&
                socket.bufferedAmount < 262144) {

                socket.send(event.data.buffer);
            }
        };

        source.connect(processor);


        // Maintenir le traitement sans retour sonore
        const mute = audioContext.createGain();

        mute.gain.value = 0;

        processor.connect(mute);

        mute.connect(audioContext.destination);


        document.getElementById("sample-rate").textContent =
            "Sample rate : " +
            audioContext.sampleRate +
            " Hz";

        stopButton.disabled = false;

        updateLevel();

    } catch (error) {

        if (currentGeneration === generation) {

            await stopMicrophone();

            statusText.textContent =
                "Erreur : " + error.message;

            if (aiEnabled) {

                updateFace(
                    "error",
                    "Activez le microphone manuellement"
                );
            }

            console.error(error);
        }

    } finally {

        starting = false;

        if (!stream && !stopping) {
            startButton.disabled = !aiEnabled;
        }
    }
}


// ==========================================
// AFFICHER LE NIVEAU SONORE
// ==========================================

function updateLevel() {

    if (!analyser) {
        return;
    }

    const data =
        new Float32Array(analyser.fftSize);

    analyser.getFloatTimeDomainData(data);

    let sum = 0;

    for (let i = 0; i < data.length; i++) {

        sum += data[i] * data[i];
    }

    const rms =
        Math.sqrt(sum / data.length);

    level.value =
        Math.min(rms * 500, 100);

    animationId =
        requestAnimationFrame(updateLevel);
}


// ==========================================
// ARRETER LE MICROPHONE
// ==========================================

async function stopMicrophone() {

    if (stopping) {
        return;
    }

    wakeStateChanged("");
    stopping = true;
    generation++;

    try {

        clearTimeout(animationTimer);

        cancelAnimationFrame(animationId);

        animationTimer = null;
        animationId = null;

        if (processor) {

            processor.port.onmessage = null;

            processor.disconnect();

            processor = null;
        }

        if (socket) {

            socket.onopen = null;
            socket.onmessage = null;
            socket.onclose = null;

            socket.close();

            socket = null;
        }

        if (stream) {

            stream.getTracks().forEach(
                track => track.stop()
            );

            stream = null;
        }

        analyser = null;

        if (audioContext) {

            const context = audioContext;

            audioContext = null;

            if (context.state !== "closed") {

                await context.close();
            }
        }

        level.value = 0;

        statusText.textContent =
            "Microphone arrêté";

    } finally {

        stopping = false;

        startButton.disabled = !aiEnabled || starting;

        stopButton.disabled = true;
    }
}


// ==========================================
// BOUTONS MANUELS
// ==========================================

startButton.addEventListener(
    "click",
    startMicrophone
);

stopButton.addEventListener(
    "click",
    stopMicrophone
);


// ==========================================
// DEMARRAGE AUTOMATIQUE DU MICROPHONE
// ==========================================

window.addEventListener("load", async () => {

    try {

        const response = await fetch("/status");

        if (!response.ok) {

            throw new Error("Serveur indisponible");
        }

        const result = await response.json();

        // Recuperer le veritable etat de l'IA
        aiEnabled = result.ai_enabled;

        const aiButton =
            document.getElementById("ai-toggle");

        const aiStatus =
            document.getElementById("ai-status");

        if (aiEnabled) {

            startButton.disabled = false;

            aiButton.textContent =
                "Arrêter le modèle IA";

            aiButton.className = "danger";

            aiStatus.textContent =
                "IA disponible";

            await startMicrophone();

        } else {

            startButton.disabled = true;

            stopButton.disabled = true;

            aiButton.textContent =
                "Redémarrer le modèle IA";

            aiButton.className = "primary";

            aiStatus.textContent =
                "IA désactivée";

            updateFace(
                "disabled",
                "Assistant désactivé"
            );
        }

    } catch (error) {

        console.error(
            "Erreur de démarrage automatique :",
            error
        );

        statusText.textContent =
            "Erreur de connexion au serveur";
    }
});


new MutationObserver(() => {
    const state = document.getElementById("face").dataset.state;
    if (state && state !== wakeState) wakeStateChanged(state);
    else refreshWakeButton();
}).observe(document.getElementById("face"), {attributes:true, attributeFilter:["data-state"]});
