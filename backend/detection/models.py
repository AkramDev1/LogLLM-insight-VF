import numpy as np
import pickle, os, warnings, json, re
warnings.filterwarnings("ignore")

# ── Content-based anomaly indicators ────────────────────────────────────
# Strong, unambiguous markers of an abnormal/malicious log line. These are
# meaningful regardless of the (pretrained) model's feature mapping, so they
# form a reliable detection trigger alongside the adaptive AE score.
_CONTENT_RE = re.compile(
    r"(error|fatal|critical|\bcrit\b|panic|segfault|sigsegv|core dumped|"
    r"exception|traceback|stack ?trace|"
    r"corrupt|out of memory|oom[_ -]?kill|killed process|cannot allocate|"
    r"no space left|disk full|"
    r"failed password|authentication failure|invalid user|access denied|"
    r"unauthorized|permission denied|"
    r"connection refused|connection reset|broken pipe|timed out|\btimeout\b|"
    r"too many (?:open|connections|requests)|"
    r"ufw block|\[block\]|\bblocked\b|port ?scan|nmap|masscan|"
    r"brute[ -]?force|intrusion|malware|exploit|\battack\b|"
    r"internal server error|bad gateway|service unavailable|gateway timeout|"
    r"\b50[0-9]\b\s|status[=:]\s*5\d{2}|"
    r"not valid|lost heartbeat|marked dead|shutting down)",
    re.IGNORECASE,
)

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


def _read_h5_architecture(path):
    """Lit les vraies dimensions des couches depuis le fichier H5."""
    info = {
        "input_dim": None,
        "lstm_units": [],
        "dense_units": [],
        "embedding_dim": None,
        "embedding_vocab": None,
        "window_size": None,
        "is_lstm": False,
        "output_dim": None,
    }
    try:
        with h5py.File(path, "r") as f:
            mw = f.get("model_weights", {})
            for layer_name in mw.keys():
                ln = layer_name.lower()
                grp = mw[layer_name]
                for sub in grp.keys():
                    sg = grp[sub]
                    for wname in sg.keys():
                        w = sg[wname][:]
                        shape = w.shape

                        if "embedding" in ln and "embedding" in wname.lower():
                            info["is_lstm"] = True
                            info["embedding_vocab"] = shape[0]
                            info["embedding_dim"]   = shape[1]
                            print(f"  [H5] Embedding: vocab={shape[0]} dim={shape[1]}")

                        elif "lstm" in ln and "kernel" in wname.lower() and len(shape)==2:
                            units = shape[1] // 4
                            info["lstm_units"].append(units)
                            print(f"  [H5] LSTM layer '{layer_name}': {shape} -> {units} units")

                        elif "dense" in ln and "kernel" in wname.lower() and len(shape)==2:
                            info["dense_units"].append(shape[1])
                            info["output_dim"] = shape[1]
                            print(f"  [H5] Dense '{layer_name}': {shape} -> {shape[1]} units")

                        elif "enc_1" in ln and "kernel" in wname.lower():
                            info["input_dim"] = shape[0]
                            print(f"  [H5] AE input_dim={shape[0]}")

            # Lire config pour window_size
            cfg = f.attrs.get("model_config", "{}")
            if isinstance(cfg, bytes): cfg = cfg.decode()
            model_cfg = json.loads(cfg)
            layers = model_cfg.get("config", {}).get("layers", [])
            for layer in layers:
                lc = layer.get("config", {})
                bs = lc.get("batch_input_shape") or lc.get("batch_shape")
                if bs and len(bs) == 2:
                    info["window_size"] = bs[-1]
                    print(f"  [H5] window_size={bs[-1]}")
                    break
    except Exception as e:
        print(f"  [H5] Read error: {e}")
    return info


def _load_keras_model(path):
    try:
        m = tf.keras.models.load_model(path, compile=False)
        print(f"  [OK] Standard load: {path}")
        return m
    except Exception as e:
        print(f"  [WARN] Standard failed: {e}")

    print(f"  [INFO] Reconstruction depuis poids H5...")
    arch = _read_h5_architecture(path)

    if arch["is_lstm"]:
        return _build_lstm(path, arch)
    else:
        return _build_autoencoder(path, arch)


def _build_autoencoder(path, arch):
    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import Dense, BatchNormalization, Dropout, LeakyReLU

    input_dim = arch.get("input_dim") or 38
    enc_dim   = min(128, input_dim)
    mid_dim   = max(16, input_dim // 2)
    lat_dim   = max(8, input_dim // 4)

    print(f"  [BUILD-AE] input={input_dim} enc={enc_dim} mid={mid_dim} lat={lat_dim}")

    inputs  = Input(shape=(input_dim,), name="input")
    x = Dense(enc_dim, name="enc_1")(inputs)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    x = Dense(mid_dim, name="enc_2")(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    e = Dense(lat_dim, activation="relu", name="latent")(x)
    x = Dense(mid_dim, name="dec_1")(e)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dense(enc_dim, name="dec_2")(x)
    x = BatchNormalization()(x)
    x = LeakyReLU(0.1)(x)
    x = Dropout(0.1)(x)
    out = Dense(input_dim, activation="sigmoid", name="output")(x)

    model = Model(inputs, out, name="autoencoder")
    model.compile(optimizer="adam", loss="mse")
    model.load_weights(path, by_name=True, skip_mismatch=True)
    print(f"  [OK] AE construit: input_dim={input_dim}")
    return model


def _build_lstm(path, arch):
    from tensorflow.keras import Model, Input
    from tensorflow.keras.layers import Embedding, LSTM, Dense, Dropout

    vocab   = arch.get("embedding_vocab") or 40
    emb_dim = arch.get("embedding_dim")   or 32
    win     = 10  # Force depuis lstm_config (H5 window_size incorrect)
    units   = arch.get("lstm_units", [])
    denses  = arch.get("dense_units", [])

    # Recuperer les vraies unites LSTM
    u1 = units[0] if len(units) > 0 else 64
    u2 = units[1] if len(units) > 1 else u1 // 2

    # Output = derniere couche dense
    out_dim = denses[-1] if denses else (vocab - 1)

    # Dense intermediaire = avant-derniere si disponible
    mid_dense = denses[-2] if len(denses) > 1 else u2

    print(f"  [BUILD-LSTM] vocab={vocab} emb={emb_dim} win={win} "
          f"lstm=[{u1},{u2}] mid={mid_dense} out={out_dim}")

    inputs = Input(shape=(win,), name="sequence_input")
    x = Embedding(input_dim=vocab, output_dim=emb_dim, name="embedding")(inputs)
    x = LSTM(u1, return_sequences=True, dropout=0.2, name="lstm_1")(x)
    x = LSTM(u2, return_sequences=False, dropout=0.2, name="lstm_2")(x)
    x = Dense(mid_dense, activation="relu")(x)
    x = Dropout(0.2)(x)
    out = Dense(out_dim, activation="softmax", name="output")(x)

    model = Model(inputs, out, name="lstm_deeplog")
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    model.load_weights(path, by_name=True, skip_mismatch=True)
    print(f"  [OK] LSTM construit: vocab={vocab} win={win} units=[{u1},{u2}] out={out_dim}")
    return model


class AnomalyDetector:
    def __init__(self, models_dir="/app/models"):
        self.models_dir    = models_dir
        self.autoencoder   = None
        self.lstm_model    = None
        self.theta         = None
        self.theta_dynamic = None
        self.lstm_config   = {}
        # Suivi qualite LSTM
        self._lstm_calls   = 0
        self._lstm_ones    = 0
        # ── Adaptive AE baseline (self-calibrating gate) ──────────────
        # EWMA mean/variance of the AE score over NORMAL traffic only.
        self._ae_mean   = None
        self._ae_var    = 0.0
        self._ae_n      = 0
        self._ae_alpha  = float(os.getenv("AE_BASELINE_ALPHA", "0.05"))
        self._ae_warmup = int(os.getenv("AE_BASELINE_WARMUP", "20"))
        self._ae_z_thr  = float(os.getenv("AE_Z_THRESHOLD", "4.0"))
        self._load()

    def _load(self):
        print("\n[DETECTOR] Chargement des modeles...")
        ae_path   = os.path.join(self.models_dir, "autoencoder.h5")
        lstm_path = os.path.join(self.models_dir, "lstm_model.h5")
        thr_path  = os.path.join(self.models_dir, "ae_threshold.pkl")
        cfg_path  = os.path.join(self.models_dir, "lstm_config.pkl")

        if os.path.exists(ae_path):
            self.autoencoder = _load_keras_model(ae_path)
        if os.path.exists(lstm_path):
            self.lstm_model  = _load_keras_model(lstm_path)

        if os.path.exists(thr_path):
            with open(thr_path, "rb") as f:
                d = pickle.load(f)
            self.theta = float(d["theta"])
            print(f"[AE] theta_original={self.theta:.6f}")

        if os.path.exists(cfg_path):
            with open(cfg_path, "rb") as f:
                self.lstm_config = pickle.load(f)
        else:
            self.lstm_config = {"window_size": 10, "k": 5, "vocab_size": 39}
        print(f"[LSTM] config={self.lstm_config}")

        self._calibrate()
        print(f"[DETECTOR] models_loaded={self.models_loaded}")

    def _calibrate(self):
        if self.autoencoder is None:
            return
        try:
            dim = self.autoencoder.input_shape[-1]
            vecs = np.random.normal(0, 0.02, (100, dim)).clip(0, 1).astype(np.float32)
            pred = self.autoencoder.predict(vecs, verbose=0)
            errs = np.mean(np.square(vecs - pred), axis=1)
            mu, sigma = errs.mean(), errs.std()
            self.theta_dynamic = float(mu + 3 * sigma)
            print(f"[AE] theta_dynamic={self.theta_dynamic:.6f} (mu={mu:.6f} s={sigma:.6f})")
        except Exception as e:
            print(f"[AE] Calibration error: {e}")
            self.theta_dynamic = self.theta

    @property
    def models_loaded(self):
        return self.autoencoder is not None and self.lstm_model is not None

    def _theta(self):
        return self.theta_dynamic if self.theta_dynamic else (self.theta or 0.005)

    def lstm_reliability(self):
        """Retourne True si le LSTM semble fiable (pas 100% de 1.0)."""
        if self._lstm_calls < 10:
            return False  # Pas assez de donnees
        rate = self._lstm_ones / self._lstm_calls
        reliable = rate < 0.95  # Si moins de 95% de 1.0 -> fiable
        if not reliable:
            print(f"  [LSTM] Taux 1.0 = {rate:.0%} -> poids non charges, desactive")
        return reliable

    def score_ae(self, vec):
        if self.autoencoder is None:
            return 0.0
        try:
            exp = self.autoencoder.input_shape[-1]
            v   = vec.copy()
            if v.shape[0] < exp:
                v = np.pad(v, (0, exp - v.shape[0]))
            elif v.shape[0] > exp:
                v = v[:exp]
            v = np.clip(v, 0.0, 1.0).reshape(1, -1).astype(np.float32)
            xhat = self.autoencoder.predict(v, verbose=0)
            mse  = float(np.mean(np.square(v - xhat)))
            return mse / self._theta()
        except Exception as e:
            print(f"[AE] score error: {e}")
            return 0.0

    def score_lstm(self, sequence, next_event):
        if self.lstm_model is None:
            return 0.0
        try:
            k     = self.lstm_config.get("k", 5)
            seq   = sequence.reshape(1, -1).astype(np.int32)
            probs = self.lstm_model.predict(seq, verbose=0)[0]
            top_k = np.argsort(probs)[-k:]
            score = 0.0 if (next_event in top_k) else 1.0

            # Tracking fiabilite
            self._lstm_calls += 1
            if score >= 1.0:
                self._lstm_ones += 1

            return score
        except Exception as e:
            print(f"[LSTM] score error: {e}")
            return 0.0

    def fuse(self, s_ae, s_lstm, alpha=0.5):
        return alpha * s_ae + (1 - alpha) * s_lstm

    # ── Content trigger ─────────────────────────────────────────────
    @staticmethod
    def content_anomaly(text: str) -> bool:
        """True if the raw log carries a strong anomaly/attack indicator."""
        return bool(text) and bool(_CONTENT_RE.search(text))

    # ── Adaptive AE baseline (robust z-score on normal traffic) ──────
    def ae_zscore(self, s_ae: float):
        """Deviation of the current AE score from the learned-normal
        baseline, in standard deviations. Returns 0 during warmup."""
        if self._ae_mean is None or self._ae_n < self._ae_warmup:
            return 0.0
        # Floor the std so a near-constant normal baseline doesn't make the
        # z-score hypersensitive to tiny, legitimate variation.
        std = max(self._ae_var ** 0.5, 0.05 * abs(self._ae_mean), 1e-3)
        return (s_ae - self._ae_mean) / std

    def _update_baseline(self, s_ae: float):
        """EWMA update of the normal-traffic AE-score mean/variance."""
        if self._ae_mean is None:
            self._ae_mean = s_ae
            self._ae_var = 0.0
        else:
            d = s_ae - self._ae_mean
            self._ae_mean += self._ae_alpha * d
            self._ae_var = (1 - self._ae_alpha) * (self._ae_var + self._ae_alpha * d * d)
        self._ae_n += 1

    def is_anomaly(self, s_ae, s_lstm, raw_text: str = "") -> bool:
        """Hybrid adaptive gate.

        Fires if EITHER a strong content indicator is present OR the AE
        reconstruction error deviates significantly above its self-calibrated
        normal baseline. The baseline only learns from non-flagged samples,
        so anomalies don't poison it. The brittle fixed θ>1.5 rule and the
        random-noise calibration are no longer used for gating.
        """
        content = self.content_anomaly(raw_text)
        z = self.ae_zscore(s_ae)
        ae_trigger = (self._ae_n >= self._ae_warmup) and (z > self._ae_z_thr)
        result = content or ae_trigger

        if not result:
            # Only learn the baseline from traffic we consider normal.
            self._update_baseline(s_ae)

        modes = []
        if content:    modes.append("CONTENT")
        if ae_trigger: modes.append(f"AE_Z={z:.1f}")
        tag = "ANOMALIE" if result else "NORMAL"
        print(f"  [{tag}{':' + '+'.join(modes) if modes else ''}] "
              f"ae={s_ae:.3f} z={z:.2f} baseline_n={self._ae_n}")
        return result

