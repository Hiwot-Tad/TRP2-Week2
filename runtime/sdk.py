"""Only runtime capabilities available to generated apps. No provider credentials."""
import json,sys
counter=0
def rpc(kind, **values):
    global counter
    counter+=1
    print(json.dumps({"rpc":kind,"id":counter,**values}),flush=True)
    answer=json.loads(sys.stdin.readline())
    if answer.get("id")!=counter:raise RuntimeError("Broker response mismatch")
    if not answer.get("ok"):raise RuntimeError(answer.get("error","capability refused"))
    return answer.get("result")
def call(tool, **arguments):return rpc("tool",tool=tool,arguments=arguments)
def get_state(key, default=None):
    result=rpc("state_get",key=key)
    return default if result is None else result
def put_state(key,value):return rpc("state_put",key=key,value=value)
def action_key(*parts):return rpc("action_key",parts=list(parts))
