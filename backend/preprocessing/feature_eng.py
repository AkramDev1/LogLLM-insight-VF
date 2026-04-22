import numpy as np
import pickle
import os
from collections import deque
from typing import List, Dict

class FeatureBuilder:
    def __init__(self, models_dir: str = "/app/models"):
        self.models_dir = models_dir
        self.template_to_idx: Dict[int, int] = {}
        self.vocab_size = 0
        self.scaler = None
        self._load_artifacts()

        # Fenêtre glissante en mémoire (dernières N lignes)
        self.window_buffer: deque = deque(maxlen=500)
        self.sequence_buffer: deque = deque(maxlen=50)  # pour LSTM

    def _load_artifacts(self):
        mapping_path = os.path.join(self.models_dir, "template_to_idx.pkl")
        scaler_path = os.path.join(self.models_dir, "scaler.pkl")

        if os.path.exists(mapping_path):
            with open(mapping_path, "rb") as f:
                self.template_to_idx = pickle.load(f)
            self.vocab_size = len(self.template_to_idx)

        if os.path.exists(scaler_path):
            with open(scaler_path, "rb") as f:
                self.scaler = pickle.load(f)

    def add_event(self, cluster_id: int):
        """Ajoute un événement aux buffers."""
        self.window_buffer.append(cluster_id)
        self.sequence_buffer.append(
            self.template_to_idx.get(cluster_id, 0)
        )

    def get_count_vector(self) -> np.ndarray:
        """Retourne le vecteur de comptage normalisé pour l'Autoencoder."""
        if self.vocab_size == 0:
            return np.zeros(1)
        vec = np.zeros(self.vocab_size, dtype=np.float32)
        for cid in self.window_buffer:
            idx = self.template_to_idx.get(cid, 0)
            if idx < self.vocab_size:
                vec[idx] += 1

        if self.scaler is not None:
            vec = self.scaler.transform(vec.reshape(1, -1))[0]
        return vec

    def get_sequence(self, window_size: int = 10) -> np.ndarray:
        """Retourne la dernière séquence pour le LSTM."""
        buf = list(self.sequence_buffer)
        if len(buf) < window_size:
            buf = [0] * (window_size - len(buf)) + buf
        return np.array(buf[-window_size:], dtype=np.int32)