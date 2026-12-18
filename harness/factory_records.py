"""Append-only factory evidence, secret redaction and real stage accounting."""
import json, threading, time
from pathlib import Path
from datetime import datetime, timezone

def now():
    return datetime.now(timezone.utc).isoformat()

class Records:
    def __init__(self, root, secrets=()):
        self.root=Path(root); self.lock=threading.RLock()
        self.secrets=tuple(s for s in secrets if s and len(s)>6)
    def clean(self, value):
        if isinstance(value,dict):
            return {k:("[REDACTED]" if any(x in k.lower() for x in
                ("token","secret","api_key","authorization")) and k not in
                ("input_tokens","output_tokens","total_tokens","tokens","reasoning_tokens","cached_tokens") else self.clean(v))
                for k,v in value.items()}
        if isinstance(value,list):return [self.clean(v) for v in value]
        if isinstance(value,str):
            for secret in self.secrets:value=value.replace(secret,"[REDACTED]")
        return value
    def append(self, folder, name, record):
        # Caller IDs must already be normalized. Disallow traversal here too.
        if Path(name).name!=name:raise ValueError("unsafe_record_name")
        path=self.root/folder/name
        with self.lock:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("a",encoding="utf-8") as f:
                f.write(json.dumps(self.clean({"at":now(),**record}),ensure_ascii=False)+"\n")
    def stage(self, context, stage, started, outcome, **extra):
        self.append("ledger","factory-stages.jsonl",{
            **context,"stage":stage,"elapsed_ms":round((time.monotonic()-started)*1000),
            "outcome":outcome,**extra})
