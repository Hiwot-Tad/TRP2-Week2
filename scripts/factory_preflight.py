"""Read-only readiness checks. Never prints secrets or starts a graded run."""
import json,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.factory_config import load_config,load_credentials
from harness.factory_runtime import DockerRuntime
root=Path(__file__).resolve().parents[1]
checks=[]
try:
    config=load_config(sys.argv[1] if len(sys.argv)>1 else None);checks.append({"check":"configuration","ok":True})
    keys={}
    for path in config.get("credentials_files",[config.get("credentials_file")]):
        keys.update({k:v for k,v in load_credentials(path).items() if v})
    for role,model in config["models"].items():
        checks.append({"check":role+"_credential","ok":bool(keys.get(model["key_env"])),"model":model["id"]})
    try:DockerRuntime(root,config).preflight();checks.append({"check":"runtime_image","ok":True})
    except Exception:checks.append({"check":"runtime_image","ok":False,"fix":"Start Docker and build runtime/Dockerfile"})
    checks.append({"check":"github_publication_authorized","ok":config["github"]["enabled"] or not config["publish_required"]})
except Exception as exc:checks.append({"check":"configuration","ok":False,"error":type(exc).__name__+":"+str(exc)[:120]})
print(json.dumps({"ready":all(c["ok"] for c in checks),"checks":checks},indent=2))
sys.exit(not all(c["ok"] for c in checks))
