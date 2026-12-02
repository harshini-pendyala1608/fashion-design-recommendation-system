"""Loads the trained model bundle once and caches it; reload() is called after retraining."""
from __future__ import annotations

import json
import threading

import joblib

from app.config import settings

_lock = threading.Lock()
_bundle: dict | None = None


class ModelsNotTrained(RuntimeError):
    pass


def get() -> dict:
    global _bundle
    if _bundle is None:
        with _lock:
            if _bundle is None:
                path = settings.artifacts_dir / "model_bundle.joblib"
                if not path.exists():
                    raise ModelsNotTrained("Models have not been trained yet. Run: python -m ml.train")
                _bundle = joblib.load(path)
    return _bundle


def reload() -> None:
    global _bundle
    with _lock:
        _bundle = None


def metrics() -> dict:
    path = settings.artifacts_dir / "metrics.json"
    if not path.exists():
        raise ModelsNotTrained("Models have not been trained yet. Run: python -m ml.train")
    return json.loads(path.read_text(encoding="utf-8"))


def cluster_names() -> dict[int, str]:
    try:
        return {p["id"]: p["name"] for p in get()["cluster_profiles"]}
    except ModelsNotTrained:
        return {}
