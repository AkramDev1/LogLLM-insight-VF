import numpy as np
import pickle, os, warnings
warnings.filterwarnings("ignore")

os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"]  = "3"

import tensorflow as tf
import h5py

# ── Patch Keras ────────────────────────────────────────────────────
try:
    from keras.src.engine import input_layer as _il
    @classmethod
    def _patched(cls, config):
        config.pop("batch_shape", None)
        config.pop("optional", None)
        return cls(**config)
    _il.InputLayer.from_config = _patched
except Exception:
    pass

def _load_keras_model(path):
    try:
        m = tf.keras.models.load_model(path, compile=False)
        print(f"  [OK] Standard: {path}")
        return m
    except Exception as e1:
        print(f"  [WARN] Standard failed: {e1}")
    try:
        return _rebuild_from_weights(path)
    except Exception as e2:
        print(f"  [ERROR] Rebuild failed: {e2}")
        return None

def _rebuild_from_weights(path):
    with h5py.File(path, "r") as f:
        layer_names = list(f.get("model_weights", {}).keys())
        is_lstm = any("lstm" in n.lower() or "embedding" in n.lower() for n in layer_names)
        try:
            cfg = f.attrs.get("model_config", "{}")
            if isinstance(cfg, bytes): cfg = cfg.decode()
            import json
            model_cfg = json.loads(cfg)
            layers = model_cfg.get("config", {}).get("layers", [])
        except:
            layers = []

    if is_lstm:
        return _rebuild_lstm(path, layers)
    else:
        return _rebuild_autoencoder(path, layers)

def _rebuild_autoencoder(path, layers):
    input_dim = None
    for layer in layers:
        lc = layer.get("config", {})
        bs = lc.get("batch_input_shape") or lc.get("batch_shape")
        if bs:
            input_dim = bs[-1]
            break
    if input_dim is None:
        input_dim = 38
    print(f"  [INFO] AE input_dim={input_dim}")

    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import Dense, BatchNormalization, Dropout
    from tensorflow.keras.layers import LeakyReLU

    enc_dim = min(128, input_dim)
    mid_dim = max(16, input_dim // 2)
    lat_dim = max(8,  input_dim // 4)

    inputs  = Input(shape=(input_dim,), name="input")
    x = Dense(enc_dim, name="enc_1")(inputs)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    x = Dense(mid_dim, name="enc_2")(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    encoded = Dense(lat_dim, activation="relu", name="latent")(x)
    x = Dense(mid_dim, name="dec_1")(encoded)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dense(enc_dim, name="dec_2")(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    decoded = Dense(input_dim, activation="sigmoid", name="output")(x)

    model = Model(inputs, decoded, name="autoencoder")
    model.compile(optimizer="adam", loss="mse")
    model.load_weights(path, by_name=True, skip_mismatch=True)
    print(f"  [OK] AE reconstruit: {path}")
    return model

def _rebuild_lstm(path, layers):
    vocab_size  = None
    window_size = None
    output_dim  = None
    emb_dim     = 64

    for layer in layers:
        lc = layer.get("config", {})
        cn = layer.get("class_name", "")
        if cn == "Embedding":
            vocab_size = lc.get("input_dim")
            output_dim = lc.get("output_dim", 64)
            emb_dim    = output_dim
        bs = lc.get("batch_input_shape") or lc.get("batch_shape")
        if bs and len(bs) == 2:
            window_size = bs[-1]

    vocab_size  = vocab_size  or 40
    window_size = window_size or 10

    # Detecter la taille reelle des couches LSTM depuis les poids
    lstm1_units = 64
    lstm2_units = 32
    dense_out   = vocab_size - 1

    try:
        with h5py.File(path, "r") as f:
            mw = f.get("model_weights", {})
            for name in mw.keys():
                if "lstm_1" in name.lower() or "lstm" in name.lower():
                    grp = mw[name]
                    for sub in grp.keys():
                        for wname in grp[sub].keys():
                            w = grp[sub][wname][:]
                            if "kernel" in wname and len(w.shape) == 2:
                                lstm1_units = w.shape[1] // 4
                                print(f"  [INFO] LSTM units detectes: {lstm1_units}")
                                break
                        break
                    break
            # Detecter output dense
            for name in mw.keys():
                if "dense" in name.lower():
                    grp = mw[name]
                    for sub in grp.keys():
                        for wname in grp[sub].keys():
                            w = grp[sub][wname][:]
                            if "kernel" in wname and len(w.shape) == 2:
                                dense_out = w.shape[1]
                                print(f"  [INFO] Dense out detecte: {dense_out}")
    except Exception as e:
        print(f"  [WARN] Detection auto failed: {e}")

    lstm2_units = max(lstm1_units // 2, 16)
    print(f"  [INFO] LSTM: vocab={vocab_size} window={window_size} lstm1={lstm1_units} lstm2={lstm2_units} out={dense_out} emb={emb_dim}")

    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import Embedding, LSTM, Dense, Dropout

    inputs  = Input(shape=(window_size,), name="sequence_input")
    x = Embedding(input_dim=vocab_size, output_dim=emb_dim, name="embedding")(inputs)
    x = LSTM(lstm1_units, return_sequences=True, dropout=0.2, name="lstm_1")(x)
    x = LSTM(lstm2_units, return_sequences=False, dropout=0.2, name="lstm_2")(x)
    x = Dense(lstm2_units, activation="relu")(x)
    x = Dropout(0.2)(x)
    outputs = Dense(dense_out, activation="softmax", name="output")(x)

    model = Model(inputs, outputs, name="lstm_deeplog")
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    model.load_weights(path, by_name=True, skip_mismatch=True)
    print(f"  [OK] LSTM reconstruit: {path}")
    return model


class AnomalyDetector:
    def __init__(self, models_dir="/app/models"):
        self.models_dir   = models_dir
        self.autoencoder  = None
        self.lstm_model   = None
        self.theta        = None
        self.theta_dynamic = None   # seuil recalibré dynamiquement
        self.lstm_config  = {}
        self.normal_errors = []     # buffer pour recalibration
        self._load()

    def _load(self):
        print("\n[DETECTOR] Chargement...")
        ae_path   = os.path.join(self.models_dir, "autoencoder.h5")
        lstm_path = os.path.join(self.models_dir, "lstm_model.h5")
        thr_path  = os.path.join(self.models_dir, "ae_threshold.pkl")
        cfg_path  = os.path.join(self.models_dir, "lstm_config.pkl")

        if os.path.exists(ae_path):
            self.autoencoder = _load_keras_model(ae_path)
        if os.path.exists(lstm_path):
            self.lstm_model = _load_keras_model(lstm_path)

        if os.path.exists(thr_path):
            with open(thr_path, "rb") as f:
                d = pickle.load(f)
            self.theta = float(d["theta"])
            print(f"[AE] theta_original = {self.theta:.6f}")

        if os.path.exists(cfg_path):
            with open(cfg_path, "rb") as f:
                self.lstm_config = pickle.load(f)
            print(f"[LSTM] config = {self.lstm_config}")
        else:
            self.lstm_config = {"window_size": 10, "k": 5, "vocab_size": 39}

        print(f"[DETECTOR] models_loaded = {self.models_loaded}")

        # Calibration initiale avec vecteur zero
        self._calibrate_initial()

    def _calibrate_initial(self):
        """
        Estime un seuil dynamique en passant des vecteurs zero
        (comportement d'un systeme au repos).
        """
        if self.autoencoder is None:
            return
        try:
            input_dim = self.autoencoder.input_shape[-1]
            # Generer 50 vecteurs "normaux" vides
            normal_vecs = np.zeros((50, input_dim), dtype=np.float32)
            # Ajouter un peu de bruit gaussien faible
            normal_vecs += np.random.normal(0, 0.01, normal_vecs.shape)
            normal_vecs = np.clip(normal_vecs, 0, 1)

            preds  = self.autoencoder.predict(normal_vecs, verbose=0)
            errors = np.mean(np.square(normal_vecs - preds), axis=1)

            mu    = float(errors.mean())
            sigma = float(errors.std())
            # Seuil dynamique = mu + 3*sigma (meme principe qu entrai nement)
            self.theta_dynamic = mu + 3 * sigma
            print(f"[AE] theta_dynamic = {self.theta_dynamic:.6f}  (mu={mu:.6f} sigma={sigma:.6f})")
        except Exception as e:
            print(f"[AE] Calibration failed: {e}")
            self.theta_dynamic = self.theta

    @property
    def models_loaded(self):
        return self.autoencoder is not None and self.lstm_model is not None

    def _effective_theta(self):
        """Retourne le meilleur seuil disponible."""
        if self.theta_dynamic is not None and self.theta_dynamic > 0:
            return self.theta_dynamic
        return self.theta if self.theta else 0.005

    def score_ae(self, vec):
        if self.autoencoder is None:
            return 0.0
        try:
            expected = self.autoencoder.input_shape[-1]
            v = vec.copy()
            if v.shape[0] < expected:
                v = np.pad(v, (0, expected - v.shape[0]))
            elif v.shape[0] > expected:
                v = v[:expected]

            v = np.clip(v, 0, 1)
            x     = v.reshape(1, -1).astype(np.float32)
            x_hat = self.autoencoder.predict(x, verbose=0)
            mse   = float(np.mean(np.square(x - x_hat)))

            theta = self._effective_theta()
            score = mse / theta if theta > 0 else 0.0
            return float(score)
        except Exception as e:
            print(f"[AE] score error: {e}")
            return 0.0

    def score_lstm(self, sequence, next_event):
        if self.lstm_model is None:
            return 0.0
        try:
            k   = self.lstm_config.get("k", 5)
            seq = sequence.reshape(1, -1).astype(np.int32)
            probs  = self.lstm_model.predict(seq, verbose=0)[0]
            top_k  = np.argsort(probs)[-k:]
            return 0.0 if (next_event in top_k) else 1.0
        except Exception as e:
            print(f"[LSTM] score error: {e}")
            return 0.0

    def fuse(self, s_ae, s_lstm, alpha=0.5):
        return alpha * s_ae + (1 - alpha) * s_lstm

    def is_anomaly(self, s_ae, s_lstm):
        """
        Logique de detection hybride avec seuils adaptatifs.
        AE > 1.0 OU LSTM = 1.0 (hors top-k) declenche une alerte.
        """
        s_final = self.fuse(s_ae, s_lstm)

        # Detection par AE uniquement
        ae_anomaly   = s_ae   > 1.0
        # Detection par LSTM uniquement
        lstm_anomaly = s_lstm >= 1.0
        # Detection par fusion
        fused_anomaly = s_final > 1.0

        result = ae_anomaly or lstm_anomaly or fused_anomaly

        if result:
            print(f"  [DETECT] ae={s_ae:.3f} lstm={s_lstm:.3f} fused={s_final:.3f} -> ANOMALIE")
        return result
