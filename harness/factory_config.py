"""Explicit, fail-closed configuration for the reusable Relay factory."""
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load_config(path=None):
    path = Path(path or os.environ.get("FACTORY_CONFIG", ROOT/"factory.example.json"))
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    for role in ("builder", "examiner"):
        model = config["models"][role]
        if not model.get("id") or model["id"].startswith("SET_"):
            raise ValueError("Configure a verified exact model id for "+role)
        if model.get("free_only") is not True:
            raise ValueError("Only explicitly confirmed free routes are authorized")
    if config["models"]["builder"]["id"] == config["models"]["examiner"]["id"]:
        raise ValueError("Builder and examiner must use different models")
    if not config.get("test_mode_only", False):
        raise ValueError("Factory is restricted to simulated test services")
    return config

def load_credentials(path):
    """Load only three supported keys into memory, never into generated code."""
    allowed = {"NVIDIA_API_KEY","GEMINI_API_KEY","OPENROUTER_API_KEY"}
    result = {}
    if path:
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            key = key.strip()
            if sep and key in allowed:
                result[key] = value.strip().strip('"').strip("'")
    for key in allowed:
        if os.environ.get(key):
            result[key] = os.environ[key]
    return result
