
let stream = null;
let audioContext = null;
let analyser = null;
let animationId = null;

const statusText = document.getElementById("status");
const level = document.getElementById("level");
const startButton = document.getElementById("start");
const stopButton = document.getElementById("stop");

async function startMicrophone() {

    startButton.disabled = true;

    try {

        // Demander l'autorisation du microphone
        stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                channelCount: 1,
                echoCancellation: true,
                noiseSuppression: true
            }
        });

        // Creer le contexte audio
        audioContext = new AudioContext();
        await audioContext.resume();

        // Recuperer le signal du microphone
        const source =
            audioContext.createMediaStreamSource(stream);

        // Creer un analyseur audio
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 2048;

        source.connect(analyser);

        statusText.textContent = "Microphone actif";

        document.getElementById("sample-rate").textContent =
            "Sample rate : " + audioContext.sampleRate + " Hz";

        stopButton.disabled = false;

        updateLevel();

    } catch (error) {

        await stopMicrophone();
        statusText.textContent = "Erreur : " + error.message;

    }
}


// Mesurer le niveau sonore
function updateLevel() {

    const data = new Float32Array(analyser.fftSize);

    analyser.getFloatTimeDomainData(data);

    let sum = 0;

    for (let i = 0; i < data.length; i++) {
        sum += data[i] * data[i];
    }

    const rms = Math.sqrt(sum / data.length);

    level.value = Math.min(rms * 500, 100);

    animationId = requestAnimationFrame(updateLevel);
}


// Arreter le microphone
async function stopMicrophone() {

    cancelAnimationFrame(animationId);

    if (stream) {
        stream.getTracks().forEach(track => track.stop());
        stream = null;
    }

    if (audioContext) {
        await audioContext.close();
        audioContext = null;
    }

    level.value = 0;

    statusText.textContent = "Microphone arrêté";

    startButton.disabled = false;
    stopButton.disabled = true;
}


startButton.addEventListener("click", startMicrophone);
stopButton.addEventListener("click", stopMicrophone);
