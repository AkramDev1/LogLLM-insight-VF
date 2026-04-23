import pickle
import os
from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

_template_miner = None

def get_template_miner() -> TemplateMiner:
    global _template_miner
    if _template_miner is None:
        config = TemplateMinerConfig()
        #config.load_defaults()
        config.drain_depth = 4
        config.drain_sim_th = 0.4
        config.parametrize_numeric_tokens = True
        _template_miner = TemplateMiner(config=config)
    return _template_miner

def parse_log(line: str) -> dict:
    """Parse une ligne de log et retourne son cluster_id + template."""
    miner = get_template_miner()
    result = miner.add_log_message(line)
    return {
        "cluster_id": result["cluster_id"],
        "template": result["template_mined"],
        "change_type": result["change_type"]
    }

def load_template_mapping(models_dir: str = "/app/models") -> dict:
    """Charge le mapping template → index depuis Colab."""
    path = os.path.join(models_dir, "template_to_idx.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    return {}