
let stream = null;
let audioContext = null;
let analyser = null;
let animationId = null;
let socket = null;
let processor = null;

let thinkingStart = 0;
let animationTimer = null;
let starting = false;
let stopping = false;
let generation = 0;

const statusText = document.getElementById("status");
const level = document.getElementById("level");
const startButton = document.getElementById("start");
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

            socket.send(JSON.stringify({
                type: "config",
                sample_rate: audioContext.sampleRate
            }));

            statusText.textContent =
                "Microphone connecté au Raspberry Pi";

            updateFace(
                "waiting",
                "En attente de commande"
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

            clearTimeout(animationTimer);


            // Reception des etats
            if (result.type === "state") {

                if (result.state === "sleep") {

                    updateFace(
                        "sleep",
                        "Alumo est en veille..."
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

                return;
            }


            // ==================================
            // RESULTAT DE LA PREDICTION CNN
            // ==================================

            if (result.type === "prediction") {

                const elapsed =
                    performance.now() - thinkingStart;

                const delay =
                    Math.max(0, 700 - elapsed);

                animationTimer = setTimeout(() => {

                    if (!aiEnabled ||
                        socket !== currentSocket ||
                        socket.readyState !== WebSocket.OPEN) {
                        return;
                    }

                    document.getElementById("command").textContent =
                        result.command
                            ? result.command.replaceAll("_", " ")
                            : "Commande non reconnue";

                    document.getElementById("confidence").textContent =
                        "Confiance : " +
                        (result.confidence * 100).toFixed(2) +
                        " %";

                    document.getElementById("latency").textContent =
                        "Latence : " +
                        result.latency.toFixed(2) +
                        " ms";


                    if (result.command) {

                        updateFace(
                            "success",
                            "Commande reconnue"
                        );

                    } else {

                        updateFace(
                            "error",
                            "Je n'ai pas compris"
                        );
                    }


                    // Retour a l'etat waiting
                    animationTimer = setTimeout(() => {

                        if (aiEnabled &&
                            socket === currentSocket &&
                            socket.readyState === WebSocket.OPEN) {

                            updateFace(
                                "waiting",
                                "En attente de commande"
                            );
                        }

                    }, 1500);

                }, delay);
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
