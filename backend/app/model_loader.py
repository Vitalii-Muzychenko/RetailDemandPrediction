"""
Loads the trained models (and their shared feature metadata) once at
startup and exposes them as module-level singletons.

Expected files (place inside a `models/` subdirectory next to this file,
i.e. backend/app/models/, or set the MODEL_DIR env var to override):
  global_xgb_model.pkl
  global_lgbm_model.pkl
  sarimax_model.pkl
  feature_metadata.pkl   (produced by train_models.py — category
                          encodings + price baselines used by
                          app/feature_engineering.py)
"""
import os
import pickle
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Default: <backend>/app/models/  (override with the MODEL_DIR env var)
MODEL_DIR = Path(os.getenv("MODEL_DIR", Path(__file__).parent / "models"))


def _load(filename: str):
    path = MODEL_DIR / filename
    if not path.exists():
        logger.warning("Model file not found: %s — returning None", path)
        return None
    try:
        with open(path, "rb") as f:
            model = pickle.load(f)
    except Exception as exc:
        logger.warning("Failed to load model %s (%s) — returning None", path, exc)
        return None
    logger.info("Loaded model: %s", path)
    return model


# Singletons — imported by routers via `from .. import model_loader as ml`
xgb_model        = _load("xgb_model.pkl")
lgbm_model       = _load("global_lgbm_model.pkl")
sarimax_model    = _load("sarimax_model.pkl")
feature_metadata = _load("feature_metadata.pkl")
