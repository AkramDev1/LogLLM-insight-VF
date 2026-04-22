import numpy as np
import pickle
import os
import tensorflow as tf

class AnomalyDetector:
    def __init__(self, models_dir: str = "/app/models"):
        self.models_dir = models_dir
        self.autoencoder = None
        self.lstm_model = None
        self.theta = None
        self.lstm_config = {}
        self._load_models()

    def _load_models(self):
        ae_path = os.path.join(self.models_dir, "autoencoder.h5")
        lstm_path = os.path.join(self.models_dir, "lstm_model.h5")
        threshold_path = os.path.join(self.models_dir, "ae_threshold.pkl")
        lstm_config_path = os.path.join(self.models_dir, "lstm_config.pkl")

        if os.path.exists(ae_path):
            self.autoencoder = tf.keras.models.load_model(ae_path, compile=False)
            print("[AE] Autoencoder chargé.")

        if os.path.exists(lstm_path):
            self.lstm_model = tf.keras.models.load_model(lstm_path, compile=False)
            print("[LSTM] Modèle LSTM chargé.")

        if os.path.exists(threshold_path):
            with open(threshold_path, "rb") as f:
                data = pickle.load(f)
                self.theta = data["theta"]
            print(f"[AE] Seuil θ = {self.theta:.6f}")

        if os.path.exists(lstm_config_path):
            with open(lstm_config_path, "rb") as f:
                self.lstm_config = pickle.load(f)

    def score_ae(self, count_vector: np.ndarray) -> float:
        """Calcule le score d'anomalie Autoencoder (erreur MSE normalisée)."""
        if self.autoencoder is None or self.theta is None:
            return 0.0
        x = count_vector.reshape(1, -1).astype(np.float32)
        x_pred = self.autoencoder.predict(x, verbose=0)
        mse = float(np.mean(np.square(x - x_pred)))
        return mse / self.theta  # normalisé par θ

    def score_lstm(self, sequence: np.ndarray, next_event: int) -> float:
        """
        Score LSTM : 1.0 si next_event hors top-k, 0.0 sinon.
        """
        if self.lstm_model is None:
            return 0.0
        k = self.lstm_config.get("k", 9)
        seq = sequence.reshape(1, -1).astype(np.int32)
        probs = self.lstm_model.predict(seq, verbose=0)[0]
        top_k = np.argsort(probs)[-k:]
        return 0.0 if next_event in top_k else 1.0

    def fuse_scores(self, s_ae: float, s_lstm: float, alpha: float = 0.5) -> float:
        """Fusion linéaire pondérée : s_final = α·s_ae + (1-α)·s_lstm"""
        return alpha * s_ae + (1 - alpha) * s_lstm

    def is_anomaly(self, s_ae: float, s_lstm: float) -> bool:
        """Décision finale : anomalie si score fusionné > 1 OU l'un des deux > seuil."""
        s_final = self.fuse_scores(s_ae, s_lstm)
        return s_final > 1.0 or s_ae > 1.0 or s_lstm >= 1.0