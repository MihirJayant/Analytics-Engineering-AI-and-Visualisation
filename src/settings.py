"""Reads config.yaml and sets up logging. No pipeline logic is here."""
import logging
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config(path=None):
    """Read the YAML settings file.

    INPUT:  path of a config file (default is config.yaml in the project folder)
    OUTPUT: dict of settings. Every entry under `paths` becomes a full Path,
            made from the config file's own folder.
    """
    path = Path(path) if path else PROJECT_ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    base = path.resolve().parent
    cfg["paths"] = {name: (base / value).resolve() for name, value in cfg["paths"].items()}
    return cfg


def get_logger(log_file):
    """Log to the screen and to a file, with the time on every line.

    INPUT:  path of the log file (its folder is made if it is not there)
    OUTPUT: a logger called "pipeline"
    """
    log_file = Path(log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("pipeline")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()  # if I run two times in one session, lines should not come double
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")
    for handler in (logging.StreamHandler(), logging.FileHandler(log_file, encoding="utf-8")):
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    return logger
