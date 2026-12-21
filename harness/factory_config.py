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
        if model.get("structured_output") is not None:
            if model.get("provider")!="nvidia" or not isinstance(model["structured_output"],dict):
                raise ValueError("NVIDIA structured-output capabilities must be an object on an NVIDIA model")
            capability=model["structured_output"]
            mode=capability.get("mode","prompt_only")
            if mode not in ("prompt_only","json_object","json_schema","guided_json"):
                raise ValueError("Unsupported NVIDIA structured-output mode")
            if mode=="guided_json" and capability.get("endpoint_kind")!="self_hosted_nim":
                raise ValueError("guided_json requires an explicitly configured self-hosted NIM endpoint")
        if model.get("free_only") is not True:
            if role!="builder" or model.get("provider")!="openrouter":
                raise ValueError("Paid routes are only supported for the explicitly configured OpenRouter builder")
            if model.get("base_url")!="https://openrouter.ai/api/v1" or model.get("key_env")!="OPENROUTER_API_KEY":
                raise ValueError("OpenRouter builder must use the official endpoint and dedicated key")
            pool=[model["id"],*model.get("fallback_ids",[])]
            if len(pool)!=2 or len(set(pool))!=2 or any(not isinstance(x,str) or not x for x in pool):
                raise ValueError("OpenRouter builder needs one distinct primary and one backup")
            ceilings=model.get("price_ceiling_per_million",{})
            for field in ("input","output"):
                price=ceilings.get(field)
                if isinstance(price,bool) or not isinstance(price,(int,float)) or not 0<price<=10:
                    raise ValueError("A finite OpenRouter input/output price ceiling is required")
            paid=config.get("paid_models",{})
            if type(paid.get("enabled")) is not bool:raise ValueError("Explicit paid_models.enabled is required")
            cap=paid.get("total_cap_usd")
            if isinstance(cap,bool) or not isinstance(cap,(int,float)) or not 0<=cap<=3:
                raise ValueError("OpenRouter total cap must be between zero and the available $3 allowance")
            if paid["enabled"] and cap<=0:raise ValueError("A positive paid spending cap is required")
            if model.get("id")==config["models"]["examiner"]["id"] or config["models"]["examiner"]["id"] in pool:
                raise ValueError("Builder primary and backup must differ from examiner")
    if config["models"]["builder"]["id"] == config["models"]["examiner"]["id"]:
        raise ValueError("Builder and examiner must use different models")
    reply_count=config.get("relay_reply_clients",2)
    if type(reply_count) is not int or not 1<=reply_count<=6:raise ValueError("relay_reply_clients must be between 1 and 6")
    publishing=config.get("github",{})
    if publishing.get("enabled") and (not isinstance(publishing.get("credentials_file"),str) or not publishing["credentials_file"]):
        raise ValueError("Enabled publishing requires a dedicated GitHub credential file")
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
