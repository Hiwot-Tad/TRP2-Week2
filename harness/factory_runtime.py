"""Docker-isolated generated app and host-mediated capabilities."""
import json,queue,subprocess,threading,time,uuid
from pathlib import Path
from harness.store import fingerprint
import jsonschema

READ_PREFIXES=("get_","find_","list_","read_","search_")
CONTROL_TOOLS={"view","ask_person","practice_reset","mark_build_complete","report_change_live"}
MUTATING_WORDS=("refund","credit","exchange","replacement","label","reply","note","set_status","merge",
                "update","skip","pause","cancel","swap","post","request_approval","file_")

def tool_is_mutating(tool,schema):
    if tool in CONTROL_TOOLS:return True
    if "idempotency_key" in schema.get("properties",{}):return True
    return any(word in tool for word in MUTATING_WORDS)

class RuntimeErrorSafe(RuntimeError):pass

class Broker:
    def __init__(self,world,store,run_id,product_id,schemas,records=None):
        self.world=world;self.store=store;self.run_id=run_id;self.product_id=product_id
        self.schemas=schemas;self.records=records
    def rpc(self,message,context):
        kind=message.get("rpc")
        namespace=self.run_id+":"+self.product_id
        if kind=="action_key":
            parts=message.get("parts",[])
            if not parts:raise ValueError("action_key_requires_business_scope")
            key="fx-"+fingerprint([self.run_id,self.product_id,parts])[:48]
            self.store.put("issued_keys:"+namespace,key,{"parts":parts})
            return key
        if kind=="state_get":return self.store.get("app_state:"+namespace,str(message["key"]))
        if kind=="state_put":
            if len(json.dumps(message["value"]))>200000:raise ValueError("state_value_too_large")
            return self.store.put("app_state:"+namespace,str(message["key"]),message["value"])
        if kind!="tool":raise ValueError("unknown_capability")
        tool=message["tool"];args=message.get("arguments",{})
        if tool in CONTROL_TOOLS or tool not in self.schemas:raise ValueError("tool_not_allowed")
        schema=self.schemas[tool]
        try:jsonschema.validate(args,schema)
        except jsonschema.ValidationError:raise ValueError("invalid_tool_arguments") from None
        mutating=tool_is_mutating(tool,schema)
        if mutating:
            key=args.get("idempotency_key")
            if not isinstance(key,str) or not key.startswith("fx-"):
                raise ValueError("mutation_needs_broker_action_key")
            # Require a key the broker could have issued, not a delivery-id-only retry key.
            if len(key)!=51 or not self.store.get("issued_keys:"+namespace,key):raise ValueError("invalid_action_key")
        if mutating:
            digest=fingerprint([tool,{k:v for k,v in args.items() if k!="idempotency_key"}])
            first=self.store.first("key_bindings:"+namespace,key,{"digest":digest})
            if first["digest"]!=digest:raise ValueError("idempotency_key_reused_for_different_action")
        local=getattr(self.world,"local",None)
        if local is not None:local.deadline=context.get("deadline")
        try:return self.world.call(tool,args)
        finally:
            if local is not None:local.deadline=None

class DockerRuntime:
    def __init__(self,root,config):
        self.root=Path(root);self.config=config
    def preflight(self):
        subprocess.run(["docker","image","inspect",self.config["runtime_image"]],check=True,
                       capture_output=True,timeout=20)
    def command(self,release_dir):
        release_dir=Path(release_dir).resolve()
        sdk_dir=release_dir/".runtime" if (release_dir/".runtime").is_dir() else self.root/"runtime"
        # Each candidate sees ONLY this release and immutable runtime SDK, not the root project.
        return ["docker","run","--rm","-i","--network","none","--read-only",
                "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","48",
                "--memory","256m","--cpus","1","--tmpfs","/tmp:rw,noexec,nosuid,size=16m",
                "--mount","type=bind,source="+str(release_dir)+",target=/product,readonly",
                "--mount","type=bind,source="+str(sdk_dir)+",target=/app,readonly",
                "--entrypoint","python",self.config["runtime_image"],
                "-I","-u","-c", # worker resolves fixed candidate path below
                "import runpy,sys;sys.path.insert(0,'/app');"
                "exec(open('/app/worker.py').read().replace('/app/app.py','/product/app.py'))"]
    def invoke(self,release_dir,event,broker,context):
        start=time.monotonic();deadline=min(start+self.config["max_app_seconds"],context.get("deadline",float("inf")))
        if deadline<=start:raise RuntimeErrorSafe("app_deadline_before_start")
        name="trp2-factory-"+uuid.uuid4().hex
        command=self.command(release_dir);command[2:2]=["--name",name]
        context={**context,"deadline":deadline}
        proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,text=True,encoding="utf-8",bufsize=1)
        lines=queue.Queue(maxsize=64)
        def read():
            for line in proc.stdout:
                if len(line)>262144:lines.put(None);break
                lines.put(line)
            lines.put(None)
        threading.Thread(target=read,daemon=True).start()
        count=0;rpc_count=0
        try:
            proc.stdin.write(json.dumps(event)+"\n");proc.stdin.flush()
            while True:
                remain=deadline-time.monotonic()
                if remain<=0:raise RuntimeErrorSafe("app_deadline")
                try:line=lines.get(timeout=remain)
                except queue.Empty:raise RuntimeErrorSafe("app_deadline")
                if line is None:raise RuntimeErrorSafe("app_exited_or_output_too_large")
                try:message=json.loads(line)
                except ValueError:raise RuntimeErrorSafe("app_invalid_json")
                if message.get("done"):
                    if message.get("error"):raise RuntimeErrorSafe("app_"+message["error"])
                    result=message.get("result",{})
                    if result.get("status") not in ("handled","deferred","rejected"):
                        raise RuntimeErrorSafe("invalid_app_status")
                    if not isinstance(result.get("summary"),str):raise RuntimeErrorSafe("missing_app_summary")
                    return {"status":result["status"],"summary":result["summary"][:2000]}
                rpc_count+=1
                if rpc_count>128:raise RuntimeErrorSafe("app_rpc_budget")
                if message.get("rpc")=="tool":count+=1
                if count>self.config["max_tool_calls_per_delivery"]:raise RuntimeErrorSafe("app_tool_budget")
                try:
                    value=broker.rpc(message,context)
                    reply={"id":message.get("id"),"ok":True,"result":value}
                except Exception as exc:
                    code=str(exc)[:100] if isinstance(exc,ValueError) else type(exc).__name__
                    context.setdefault("diagnostics",[]).append(code)
                    reply={"id":message.get("id"),"ok":False,"error":code}
                proc.stdin.write(json.dumps(reply)+"\n");proc.stdin.flush()
        finally:
            if proc.poll() is None:proc.kill()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:pass
            if proc.stdin:proc.stdin.close()
            if proc.stdout:proc.stdout.close()
            # Remove only the unique container launched by this invocation, including on timeout.
            try:subprocess.run(["docker","rm","--force",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            except subprocess.TimeoutExpired:pass
