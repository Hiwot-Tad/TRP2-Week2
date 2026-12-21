"""Reusable Factory endpoint over Relay. Wednesday worker remains separately runnable."""
import json,sys,threading,time
from datetime import datetime,timezone
from pathlib import Path
from harness.relay import Relay,ROOT
from harness.factory_config import load_config,load_credentials
from harness.factory_records import Records,now
from harness.github_auth import load_github_credentials
from harness.factory_models import Models
from harness.factory_pipeline import Pipeline
from harness.factory_runtime import Broker,RuntimeErrorSafe
from harness.world import World
from harness.store import fingerprint

class LiveApp:
    def __init__(self,factory,run_id,product_id,world):
        self.factory=factory;self.run_id=run_id;self.product_id=product_id;self.world=world
        self.lock=threading.RLock()
    def handle(self,event,version):
        if (ROOT/".state"/("STOP-"+self.run_id)).exists():
            return {"status":"rejected","summary":"Run stopped by operator; no side effects attempted."}
        key=self.run_id+":"+self.product_id+":"+version
        release=self.factory.store.get("factory_versions",key)
        if not release:raise ValueError("unknown_runtime_version")
        broker=Broker(self.world,self.factory.store,self.run_id,self.product_id,release["schemas"],self.factory.records)
        clock=getattr(self.factory,"delivery_clock",None)
        external=getattr(clock,"deadline",None) if isinstance(clock,threading.local) else None
        deadline=(external-12) if external is not None else time.monotonic()+self.factory.factory_config.get("max_app_seconds",45)
        remaining=max(0,deadline-time.monotonic())
        if not self.lock.acquire(timeout=remaining):raise RuntimeErrorSafe("delivery_queue_deadline")
        try:
            return self.factory.pipeline.runtime.invoke(release["release_dir"],event,broker,
                {"run_id":self.run_id,"product_id":self.product_id,"version":version,"deadline":deadline})
        finally:self.lock.release()

class FactoryRelay(Relay):
    def __init__(self,registration,config=None):
        super().__init__(registration)
        self.factory_config=load_config(config)
        # A fresh connection must not silently revive historical client runs.
        self.resume_unfinished_orders=self.factory_config.get("resume_unfinished_orders",False)
        self.reply_client_count=self.factory_config.get("relay_reply_clients",2)
        keys={}
        for path in self.factory_config.get("credentials_files",[self.factory_config.get("credentials_file")]):
            keys.update({k:v for k,v in load_credentials(path).items() if v})
        redactions=[self.config["relay_key"],*keys.values()]
        publishing=self.factory_config.get("github",{})
        if publishing.get("enabled"):
            credentials=load_github_credentials(publishing.get("credentials_file"),publishing["owner"])
            redactions.append(credentials["token"])
        self.records=Records(ROOT,redactions)
        self.models=Models(self.factory_config,keys,self.store,self.records)
        self.pipeline=Pipeline(ROOT,self.factory_config,self.models,self.records,self.store)
        self.build_locks={};self.delivery_clock=threading.local()
    def handle(self,item):
        # Relay deadlines are absolute epoch milliseconds in saved messages.
        deadline_ms=item.get("deadline_ms")
        if isinstance(deadline_ms,(int,float)) and deadline_ms>1000000000000:
            remaining=deadline_ms/1000-time.time()
        elif item.get("deadline"):
            remaining=(datetime.fromisoformat(item["deadline"].replace("Z","+00:00"))-datetime.now(timezone.utc)).total_seconds()
        else:remaining=60
        self.delivery_clock.deadline=time.monotonic()+max(0,remaining)
        try:return super().handle(item)
        finally:self.delivery_clock.deadline=None
    def app(self,run_id,product_id):
        key=self.key(run_id,product_id)
        with self.lock:
            if key not in self.apps:
                order=next(v for v in self.store.all("orders").values()
                    if v.get("run_id")==run_id and v["product_id"]==product_id and v["args"].get("kind")=="new_product")
                self.apps[key]=LiveApp(self,run_id,product_id,World(order["args"]["world"],run_id,self.store))
            return self.apps[key]
    def dispatch(self,tool,args,run_id):
        if tool=="describe":
            return {"contract_version":"1","name":"Hiwot Verified Delivery Factory","version":"0.4.0",
                "repo_url":"https://github.com/Hiwot-Tad/TRP2-Week2","harnesses":["isolated-python-codegen"],
                "models":[v["id"] for v in self.factory_config["models"].values()]}
        if tool=="submit_order":
            with self.lock:return super().dispatch(tool,args,run_id)
        return super().dispatch(tool,args,run_id)
    def build(self,key):
        with self.lock:lock=self.build_locks.setdefault(key,threading.RLock())
        with lock:
            record=self.store.get("orders",key)
            if record.get("state")=="live":return
            activated=False
            args=record["args"];world=args.get("world",{});run_id=record["run_id"]
            if not str(world.get("mcp_url","")).startswith("https://"):
                return super().build(key)
            self.records.secrets=tuple(set(self.records.secrets+
                tuple(world.get(k,"") for k in ("factory_token","app_token","webhook_secret","inbound_secret") if world.get(k))))
            try:
                # Refuse expired/resumed runs before wasting provider quota.
                if world.get("expires_at"):
                    expiry=datetime.fromisoformat(world["expires_at"].replace("Z","+00:00"))
                    if expiry<=datetime.now(timezone.utc):raise ValueError("world_token_expired")
                prior=self.product(run_id,record["product_id"])
                if args["kind"]=="change" and not prior:raise ValueError("change_before_initial_release")
                factory=World(world,run_id,self.store,practice=True)
                if record.get("stage")=="release_ack_pending":
                    pending=record["release"]
                    if not prior or prior["version"]!=pending["version"]:raise ValueError("pending_release_superseded")
                    release=self.store.get("factory_versions",run_id+":"+record["product_id"]+":"+pending["version"])
                    if not release:raise ValueError("pending_release_not_found")
                else:
                    release=self.pipeline.build(args,record["product_id"],factory,
                        lambda state,stage,note:self.progress(key,state,stage,note),prior)
                version_key=run_id+":"+record["product_id"]+":"+release["version"]
                self.store.put("factory_versions",version_key,release)
                # Existing handlers retain the release they captured. Old files stay present.
                with self.lock:self.store.put("products",self.key(run_id,record["product_id"]),release)
                activated=True
                public={k:v for k,v in release.items() if k in ("product_id","version","repo_url","commit_sha")}
                if args["kind"]=="new_product":
                    result=factory.call("mark_build_complete",{"order_id":args["order_id"],"release":public})
                else:
                    result=factory.call("report_change_live",{"order_id":args["order_id"],
                        "version":release["version"],"commit_sha":release["commit_sha"]})
                record.update(state="live",stage="live",note="Healthy checked release is live",release=public)
                self.store.put("orders",key,record)
                self.records.append("evidence","factory-releases.jsonl",{
                    "run_id":run_id,"order_id":args["order_id"],"release":public,"result":result})
            except Exception as exc:
                # Never forward raw provider/network errors containing URLs, tokens or credentials.
                code=str(exc)[:160] if isinstance(exc,ValueError) else type(exc).__name__
                if activated:
                    # The checked version is already serving. Do not misreport a failed
                    # candidate or roll back after it may have performed business effects.
                    record.update(state="deploying",stage="release_ack_pending",
                        note="Checked version is serving; release notification failed",release=public,
                        notification_error=code)
                    self.store.put("orders",key,record)
                else:self.progress(key,"failed","factory",code)
                self.records.append("evidence","factory-errors.jsonl",{"run_id":run_id,"order_id":args["order_id"],
                    "error_type":type(exc).__name__,"code":code})
    def webhook(self,item):
        body=item.get("body") or {};event_type=item.get("type") or body.get("type")
        payload=body.get("data",body.get("payload",body));run_id=item.get("run_id")
        event_id=payload.get("event_id") or item.get("webhook_id") or item["message_id"]
        key=self.key(run_id,str(event_type)+":"+str(event_id))
        cached=self.store.get("webhook_events",key)
        if cached is not None:return {}
        products=[v for k,v in self.store.all("products").items() if k.startswith(str(run_id)+":")]
        if len(products)!=1:raise ValueError("webhook_requires_one_run_product")
        product=products[0]
        result=self.app(run_id,product["product_id"]).handle({"kind":event_type,"payload":payload,
            "virtual_now":body.get("timestamp") or payload.get("virtual_now"),"request_id":event_id},product["version"])
        if result["status"]=="deferred":raise ValueError("webhook_processing_incomplete")
        self.store.first("webhook_events",key,result)
        self.records.append("evidence","factory-webhooks.jsonl",{
            "run_id":run_id,"event_type":event_type,"event_id":event_id,"version":product["version"],"result":result})
        return {}

if __name__=="__main__":
    FactoryRelay(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None).run()
