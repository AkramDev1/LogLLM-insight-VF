import numpy as np
import pickle
import os
from collections import deque

class FeatureBuilder:
    def __init__(self, models_dir="/app/models"):
        self.models_dir      = models_dir
        self.template_to_idx = {}
        self.vocab_size      = 0
        self.scaler          = None
        self.window_buffer   = deque(maxlen=500)
        self.sequence_buffer = deque(maxlen=50)
        self._load()

    def _load(self):
        mp = os.path.join(self.models_dir, "template_to_idx.pkl")
        sp = os.path.join(self.models_dir, "scaler.pkl")

        if os.path.exists(mp):
            with open(mp, "rb") as f:
                self.template_to_idx = pickle.load(f)
            self.vocab_size = len(self.template_to_idx)
            print(f"[FEAT] vocab_size={self.vocab_size}")

        if os.path.exists(sp):
            with open(sp, "rb") as f:
                self.scaler = pickle.load(f)
            print("[FEAT] Scaler charge")

    def add_event(self, cluster_id):
        self.window_buffer.append(cluster_id)
        idx = self.template_to_idx.get(cluster_id, 0)
        self.sequence_buffer.append(idx)

    def get_count_vector(self):
        """
        Retourne un vecteur de comptage normalise de taille fixe.
        Taille = vocab_size du scaler (38 pour HDFS).
        Les templates inconnus sont ignores.
        """
        if self.vocab_size == 0:
            return np.zeros(1, dtype=np.float32)

        # Taille fixe basee sur le scaler
        expected_size = self.vocab_size
        if self.scaler is not None:
            try:
                expected_size = self.scaler.n_features_in_
            except:
                pass

        vec = np.zeros(expected_size, dtype=np.float32)

        for cid in self.window_buffer:
            idx = self.template_to_idx.get(cid)
            if idx is not None and idx < expected_size:
                vec[idx] += 1.0

        # Normalisation manuelle si scaler indisponible
        if self.scaler is not None:
            try:
                vec_scaled = self.scaler.transform(vec.reshape(1, -1))[0]
                # Clipper entre 0 et 1 pour eviter les valeurs aberrantes
                vec_scaled = np.clip(vec_scaled, 0.0, 1.0)
                return vec_scaled.astype(np.float32)
            except Exception as e:
                print(f"[FEAT] Scaler error: {e}, fallback normalisation manuelle")

        # Fallback : normalisation simple entre 0 et 1
        max_val = vec.max()
        if max_val > 0:
            vec = vec / max_val
        return vec.astype(np.float32)

    def get_sequence(self, window_size=10):
        buf = list(self.sequence_buffer)
        if len(buf) < window_size:
            buf = [0] * (window_size - len(buf)) + buf
        return np.array(buf[-window_size:], dtype=np.int32)
