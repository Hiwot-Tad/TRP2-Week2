"""One event per isolated candidate process, private checks are never mounted."""
import importlib.util,json,sys,traceback
sys.path.insert(0,"/app")
try:
    spec=importlib.util.spec_from_file_location("generated_app","/app/app.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    event=json.loads(sys.stdin.readline())
    result={"status":"handled","summary":"Candidate imported; business checks are enforced separately."} if event.get("kind")=="factory.health" else module.handle(event)
    if not isinstance(result,dict):raise TypeError("handle must return a dictionary")
    print(json.dumps({"done":True,"result":result}),flush=True)
except Exception as exc:
    # No environment or trace locals are emitted. Builder may receive this error type.
    print(json.dumps({"done":True,"error":type(exc).__name__}),flush=True)
