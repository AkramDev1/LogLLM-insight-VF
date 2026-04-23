import numpy as np
import pickle, os, warnings
warnings.filterwarnings("ignore")

os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"]  = "3"

import tensorflow as tf
import h5py

# ── Patch Keras pour compatibilité InputLayer legacy ───────────────
from keras.src.engine import input_layer as _il

_orig_from_config = _il.InputLayer.from_config.__func__ \
    if hasattr(_il.InputLayer.from_config, '__func__') \
    else _il.InputLayer.from_config

@classmethod
def _patched_from_config(cls, config):
    # Supprime les clés inconnues avant de passer à Keras
    config.pop("batch_shape", None)
    config.pop("optional",    None)
    # Reconstruit batch_input_shape depuis batch_shape si besoin
    if "batch_input_shape" not in config and "batch_shape" in config:
        config["batch_input_shape"] = config.pop("batch_shape")
    return cls(**config)

try:
    _il.InputLayer.from_config = _patched_from_config
except Exception:
    pass

# ── Fonction de chargement robuste ────────────────────────────────
def _load_keras_model(path: str):
    """
    Charge un modèle Keras .h5 en gérant les incompatibilités
    de versions via plusieurs stratégies.
    """
    # Stratégie 1 : chargement standard
    try:
        model = tf.keras.models.load_model(path, compile=False)
        print(f"  [OK] Chargé (standard) : {path}")
        return model
    except Exception as e1:
        print(f"  [WARN] Standard échoué : {e1}")

    # Stratégie 2 : chargement legacy avec options
    try:
        model = tf.keras.models.load_model(
            path,
            compile=False,
            options=tf.saved_model.LoadOptions(
                experimental_io_device="/job:localhost"
            )
        )
        print(f"  [OK] Chargé (legacy options) : {path}")
        return model
    except Exception as e2:
        print(f"  [WARN] Legacy options échoué : {e2}")

    # Stratégie 3 : reconstruire l'architecture depuis les poids
    try:
        model = _rebuild_from_weights(path)
        if model:
            print(f"  [OK] Chargé (reconstruction) : {path}")
            return model
    except Exception as e3:
        print(f"  [WARN] Reconstruction échouée : {e3}")

    print(f"  [ERREUR] Impossible de charger : {path}")
    return None


def _rebuild_from_weights(path: str):
    """
    Dernier recours : lire les poids H5 directement
    et reconstruire le modèle manuellement.
    """
    with h5py.File(path, 'r') as f:
        # Détecter si c'est un AE ou LSTM
        layer_names = list(f['model_weights'].keys()) \
            if 'model_weights' in f else []
        is_lstm = any('lstm' in n.lower() or 'embedding' in n.lower()
                      for n in layer_names)

    if is_lstm:
        return _rebuild_lstm(path)
    else:
        return _rebuild_autoencoder(path)


def _rebuild_autoencoder(path: str):
    """Reconstruit l'Autoencoder depuis les poids H5."""
    with h5py.File(path, 'r') as f:
        # Trouver la dimension d'entrée
        try:
            cfg = f.attrs.get('model_config', '{}')
            import json
            if isinstance(cfg, bytes):
                cfg = cfg.decode()
            model_cfg = json.loads(cfg)
            # Extraire input_dim depuis la config
            layers = model_cfg.get('config', {}).get('layers', [])
            input_dim = None
            for layer in layers:
                lc = layer.get('config', {})
                bs = lc.get('batch_input_shape') or lc.get('batch_shape')
                if bs:
                    input_dim = bs[-1]
                    break
        except Exception:
            input_dim = None

    if input_dim is None:
        # Valeur par défaut basée sur vocab_size du projet
        input_dim = 38
        print(f"  [WARN] input_dim non trouvé, utilisation de {input_dim}")

    # Reconstruction architecture 128→64→32→64→128
    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import Dense, BatchNormalization, Dropout
    from tensorflow.keras.layers import LeakyReLU

    inputs = Input(shape=(input_dim,), name='input')
    x = Dense(128, name='enc_1')(inputs)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    x = Dense(64, name='enc_2')(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    encoded = Dense(32, activation='relu', name='latent')(x)
    x = Dense(64, name='dec_1')(encoded)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dense(128, name='dec_2')(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    decoded = Dense(input_dim, activation='sigmoid', name='output')(x)

    model = Model(inputs, decoded, name='autoencoder')
    model.compile(optimizer='adam', loss='mse')

    # Charger les poids
    model.load_weights(path, by_name=True, skip_mismatch=True)
    return model


def _rebuild_lstm(path: str):
    """Reconstruit le LSTM depuis les poids H5."""
    with h5py.File(path, 'r') as f:
        try:
            cfg = f.attrs.get('model_config', '{}')
            import json
            if isinstance(cfg, bytes):
                cfg = cfg.decode()
            model_cfg = json.loads(cfg)
            layers = model_cfg.get('config', {}).get('layers', [])
            vocab_size  = None
            window_size = None
            for layer in layers:
                lc = layer.get('config', {})
                if layer.get('class_name') == 'Embedding':
                    vocab_size = lc.get('input_dim')
                bs = lc.get('batch_input_shape') or lc.get('batch_shape')
                if bs and len(bs) == 2:
                    window_size = bs[-1]
        except Exception:
            vocab_size  = None
            window_size = None

    vocab_size  = vocab_size  or 30
    window_size = window_size or 10
    print(f"  [INFO] LSTM reconstruit : vocab={vocab_size}, window={window_size}")

    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import (Embedding, LSTM, Dense,
                                          Dropout)

    inputs = Input(shape=(window_size,), name='sequence_input')
    x = Embedding(input_dim=vocab_size, output_dim=64,
                  name='embedding')(inputs)
    x = LSTM(128, return_sequences=True, dropout=0.2,
             name='lstm_1')(x)
    x = LSTM(64, return_sequences=False, dropout=0.2,
             name='lstm_2')(x)
    x = Dense(64, activation='relu')(x)
    x = Dropout(0.2)(x)
    outputs = Dense(vocab_size, activation='softmax',
                    name='output')(x)

    model = Model(inputs, outputs, name='lstm_deeplog')
    model.compile(optimizer='adam',
                  loss='sparse_categorical_crossentropy')
    model.load_weights(path, by_name=True, skip_mismatch=True)
    return model


# ── Classe principale ──────────────────────────────────────────────
class AnomalyDetector:
    def __init__(self, models_dir: str = "/app/models"):
        self.models_dir  = models_dir
        self.autoencoder = None
        self.lstm_model  = None
        self.theta       = None
        self.lstm_config = {}
        self._load()

    def _load(self):
        print("\n[DETECTOR] Chargement des modèles...")

        # Autoencoder
        ae_path = os.path.join(self.models_dir, "autoencoder.h5")
        if os.path.exists(ae_path):
            self.autoencoder = _load_keras_model(ae_path)
        else:
            print(f"[AE] ERREUR : {ae_path} non trouvé")

        # LSTM
        lstm_path = os.path.join(self.models_dir, "lstm_model.h5")
        if os.path.exists(lstm_path):
            self.lstm_model = _load_keras_model(lstm_path)
        else:
            print(f"[LSTM] ERREUR : {lstm_path} non trouvé")

        # Seuil
        thr = os.path.join(self.models_dir, "ae_threshold.pkl")
        if os.path.exists(thr):
            with open(thr, "rb") as f:
                d = pickle.load(f)
            self.theta = d["theta"]
            print(f"[AE]   θ = {self.theta:.6f}")
        else:
            self.theta = 0.005
            print("[AE]   θ par défaut = 0.005")

        # Config LSTM
        cfg = os.path.join(self.models_dir, "lstm_config.pkl")
        if os.path.exists(cfg):
            with open(cfg, "rb") as f:
                self.lstm_config = pickle.load(f)
        else:
            self.lstm_config = {"window_size": 10, "k": 5,
                                "vocab_size": 29}
        print(f"[LSTM] Config : {self.lstm_config}")

        # Résumé
        print(f"\n[DETECTOR] models_loaded = {self.models_loaded}")
        if self.autoencoder:
            print(f"[AE]   Input shape : "
                  f"{self.autoencoder.input_shape}")
        if self.lstm_model:
            print(f"[LSTM] Input shape : "
                  f"{self.lstm_model.input_shape}")

    @property
    def models_loaded(self) -> bool:
        return (self.autoencoder is not None
                and self.lstm_model is not None)

    def score_ae(self, vec: np.ndarray) -> float:
        if self.autoencoder is None or self.theta is None:
            return 0.0
        try:
            x     = vec.reshape(1, -1).astype(np.float32)
            x_hat = self.autoencoder.predict(x, verbose=0)
            mse   = float(np.mean(np.square(x - x_hat)))
            return mse / self.theta
        except Exception as e:
            print(f"[AE] score_ae error: {e}")
            return 0.0

    def score_lstm(self, sequence: np.ndarray,
                   next_event: int) -> float:
        if self.lstm_model is None:
            return 0.0
        try:
            k     = self.lstm_config.get("k", 5)
            seq   = sequence.reshape(1, -1).astype(np.int32)
            probs = self.lstm_model.predict(seq, verbose=0)[0]
            top_k = np.argsort(probs)[-k:]
            return 0.0 if next_event in top_k else 1.0
        except Exception as e:
            print(f"[LSTM] score_lstm error: {e}")
            return 0.0

    def fuse(self, s_ae: float, s_lstm: float,
             alpha: float = 0.5) -> float:
        return alpha * s_ae + (1 - alpha) * s_lstm

    def is_anomaly(self, s_ae: float, s_lstm: float) -> bool:
        s = self.fuse(s_ae, s_lstm)
        return s > 1.0 or s_ae > 1.0 or s_lstm >= 1.0