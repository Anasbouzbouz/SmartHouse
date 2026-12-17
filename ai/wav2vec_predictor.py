"""Prédicteur Wav2Vec2 + MLP ALUMO, entièrement local et CPU."""
import json
from pathlib import Path

import joblib
import numpy as np
import torch
from torch import nn
from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2Model

from audio.wav2vec_preprocessing import SAMPLE_RATE, TARGET_LENGTH, prepare_waveform

MODEL_DIR = Path(__file__).resolve().parent / "models" / "final_model"
CONFIDENCE_THRESHOLD = 0.85
COMMAND_ALIASES = {
    "temperature": "demande_temperature",
    "humidite": "demande_humidite",
}


class Wav2VecPredictor:
    def __init__(self, model_dir=MODEL_DIR, threshold=CONFIDENCE_THRESHOLD):
        self.model_dir = Path(model_dir)
        self.threshold = float(threshold)
        if not 0 <= self.threshold <= 1:
            raise ValueError("Seuil de confiance invalide.")
        with (self.model_dir / "classes.json").open(encoding="utf-8") as f:
            self.classes = json.load(f)
        if not isinstance(self.classes, list) or not self.classes or any(
            not isinstance(label, str) for label in self.classes
        ) or len(set(self.classes)) != len(self.classes):
            raise ValueError("Liste des classes invalide.")

        encoder_dir = self.model_dir / "wav2vec2"
        self.extractor = Wav2Vec2FeatureExtractor.from_pretrained(
            encoder_dir, local_files_only=True
        )
        self.encoder = Wav2Vec2Model.from_pretrained(
            encoder_dir, local_files_only=True, use_safetensors=True
        ).cpu().eval()
        hidden = self.encoder.config.hidden_size
        if hidden != 512 or self.extractor.sampling_rate != SAMPLE_RATE:
            raise ValueError("Configuration de l'encodeur incompatible.")

        # Charger uniquement le scaler fourni par votre entraînement de confiance.
        self.scaler = joblib.load(self.model_dir / "scaler.pkl")
        if self.scaler.n_features_in_ != hidden:
            raise ValueError("Scaler incompatible avec Wav2Vec2.")

        self.classifier = nn.Sequential(
            nn.Linear(hidden, 128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(64, len(self.classes)),
        )
        self.classifier.load_state_dict(torch.load(
            self.model_dir / "classifier.pth", map_location="cpu", weights_only=True
        ), strict=True)
        self.classifier.cpu().eval()

    @torch.inference_mode()
    def probabilities(self, audio, *, prepared=False):
        if prepared:
            audio = np.asarray(audio, dtype=np.float32)
            if audio.shape != (TARGET_LENGTH,) or not np.isfinite(audio).all() or not audio.any():
                raise ValueError("Un WAV préparé doit avoir 48000 échantillons valides.")
        else:
            audio = prepare_waveform(audio)
        inputs = self.extractor(audio, sampling_rate=SAMPLE_RATE, return_tensors="pt")
        hidden = self.encoder(**inputs).last_hidden_state
        embedding = hidden.mean(dim=1).cpu().numpy()
        scaled = self.scaler.transform(embedding)
        logits = self.classifier(torch.as_tensor(scaled, dtype=torch.float32))
        scores = logits.softmax(dim=1)[0].cpu().numpy()
        if not np.isfinite(scores).all():
            raise ValueError("Probabilités invalides.")
        return scores

    def predict(self, audio, *, prepared=False):
        scores = self.probabilities(audio, prepared=prepared)
        return self.decode(scores)

    def decode(self, scores):
        index = int(np.argmax(scores))
        confidence = float(scores[index])
        label = self.classes[index]
        if confidence < self.threshold or label in ("noise", "silence", "unknown", "inconnue"):
            return None, confidence
        return COMMAND_ALIASES.get(label, label), confidence
