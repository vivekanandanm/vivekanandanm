import os
import yaml

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG_PATH = os.path.join(ROOT_DIR, "config.yaml")


def load_config(path: str = DEFAULT_CONFIG_PATH) -> dict:
    with open(path, "r") as f:
        cfg = yaml.safe_load(f)

    # Resolve relative file paths against the project root
    for section in ("backtest", "paper"):
        for key in ("data_file", "state_file", "trade_log_file"):
            if key in cfg.get(section, {}):
                value = cfg[section][key]
                if not os.path.isabs(value):
                    cfg[section][key] = os.path.join(ROOT_DIR, value)

    return cfg
