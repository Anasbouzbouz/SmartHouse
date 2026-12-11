
import numpy as np
import librosa
from collections import deque


class StreamProcessor:

    def __init__(self, sample_rate):

        self.sample_rate = sample_rate
        self.target_rate = 16000

        # Parametres de detection
        self.threshold = 0.02
        self.silence_duration = 0.6
        self.max_duration = 3.0
        self.min_duration = 0.3

        # Etat de la capture
        self.recording = False
        self.buffer = []
        self.total_samples = 0
        self.silent_samples = 0
        self.speech_samples = 0

        # Conserver environ 250 ms avant la parole
        self.pre_buffer = deque(
            maxlen=max(1, round(sample_rate * 0.25 / 4096))
        )

    def process(self, audio):

        rms = float(np.sqrt(np.mean(audio ** 2)))
        speech = rms >= self.threshold

        # Attendre le debut de la parole
        if not self.recording:

            if not speech:
                self.pre_buffer.append(audio.copy())
                return None

            self.recording = True
            self.buffer = list(self.pre_buffer)
            self.pre_buffer.clear()

            self.total_samples = sum(
                len(block) for block in self.buffer
            )

            print("Debut de parole detecte")

        # Ajouter le bloc audio
        self.buffer.append(audio.copy())
        self.total_samples += len(audio)

        if speech:
            self.silent_samples = 0
            self.speech_samples += len(audio)
        else:
            self.silent_samples += len(audio)

        duration = self.total_samples / self.sample_rate
        silence = self.silent_samples / self.sample_rate

        # Detecter la fin de la commande
        if (silence >= self.silence_duration
                or duration >= self.max_duration):

            signal = np.concatenate(self.buffer)

            speech_duration = (
                self.speech_samples / self.sample_rate
            )

            self.reset()

            if speech_duration < self.min_duration:
                return None

            print("Fin de parole detectee")

            # Convertir vers 16000 Hz
            signal = librosa.resample(
                signal,
                orig_sr=self.sample_rate,
                target_sr=self.target_rate
            )

            return signal.astype(np.float32)

        return None

    def reset(self):

        self.recording = False
        self.buffer = []
        self.total_samples = 0
        self.silent_samples = 0
        self.speech_samples = 0
        self.pre_buffer.clear()
