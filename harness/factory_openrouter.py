"""Explicit paid builder pair with conservative persistent reservations.

No calls when spending is disabled. Backups share the same cap and examiner
checks remain mandatory. Ambiguous billed requests retain their reservation.
"""
import json,time
from decimal import Decimal,InvalidOperation
import requests
from harness.factory_models import ModelError,StructuredOutputError,parse_json
from harness.store import fingerprint

class OpenRouterBuilder:
    def __init__(self,config,keys,store,records):
        self.config=config;self.keys=keys;self.store=store;self.records=records
    def reserve(self,system,user,context):
        paid=self.config.get("paid_models",{})
        if paid.get("enabled") is not True:raise ModelError("OpenRouter spending is disabled; approve a total cap first")
        cap=Decimal(str(paid.get("total_cap_usd",0)))
        if not cap.is_finite() or not 0<cap<=3:raise ModelError("Invalid OpenRouter total spending cap")
        model=self.config["models"]["builder"]
        prices=model["price_ceiling_per_million"]
        ip=Decimal(str(prices["input"]));op=Decimal(str(prices["output"]))
        if not all(x.is_finite() and x>0 for x in (ip,op)):raise ModelError("Invalid price ceilings")
        # UTF-8 bytes are deliberately conservative for text token estimates.
        # Reserve extra framing tokens and 20% margin; use the output ceiling.
        amount=((len((system+user).encode("utf-8"))+8192)*ip+self.config["max_output_tokens"]*op)/1000000*Decimal("1.20")
        order_key=context["run_id"]+":"+context["order_id"]
        # Shared Store lock + SQLite transaction serialize reservations across adapters/processes.
        with self.store.lock,self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            def get(namespace,key,default):
                row=db.execute("SELECT value FROM records WHERE namespace=? AND key=?",(namespace,key)).fetchone()
                return json.loads(row[0]) if row else default
            budget=get("paid_model_budget","openrouter-builder",{"committed_usd":0,"reported_usd":0,"attempts":0})
            if budget.get("halted"):raise ModelError("OpenRouter budget halted after billing anomaly")
            quota=get("model_budget",order_key,{"calls":0,"cost_usd":0.0})
            if quota["calls"]>=self.config["max_model_calls_per_order"]:raise ModelError("Per-order model-call budget exhausted")
            if Decimal(str(budget["committed_usd"]))+amount>cap:raise ModelError("Shared OpenRouter spending cap would be exceeded")
            budget["committed_usd"]=str(Decimal(str(budget["committed_usd"]))+amount);budget["attempts"]+=1
            quota["calls"]+=1
            for ns,key,value in (("paid_model_budget","openrouter-builder",budget),("model_budget",order_key,quota)):
                db.execute("INSERT INTO records VALUES(?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value",(ns,key,json.dumps(value)))
        return amount,order_key
    def settle(self,reserved,reported,order_key):
        # Never release an ambiguous timeout/error reservation. Missing usage is unknown, not zero.
        if reported is None:return
        try:value=Decimal(str(reported))
        except InvalidOperation:raise ModelError("Invalid OpenRouter reported cost") from None
        if not value.is_finite() or value<0:raise ModelError("Invalid OpenRouter reported cost")
        with self.store.lock,self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT value FROM records WHERE namespace='paid_model_budget' AND key='openrouter-builder'").fetchone()
            budget=json.loads(row[0]);committed=Decimal(str(budget["committed_usd"]))
            if value>reserved:budget["halted"]=True
            budget["committed_usd"]=str(committed-reserved+value)
            budget["reported_usd"]=str(Decimal(str(budget["reported_usd"]))+value)
            db.execute("UPDATE records SET value=? WHERE namespace='paid_model_budget' AND key='openrouter-builder'",(json.dumps(budget),))
            row=db.execute("SELECT value FROM records WHERE namespace='model_budget' AND key=?",(order_key,)).fetchone()
            quota=json.loads(row[0]);quota["cost_usd"]+=float(value)
            db.execute("UPDATE records SET value=? WHERE namespace='model_budget' AND key=?",(json.dumps(quota),order_key))
        if value>reserved:raise ModelError("Provider cost exceeded reservation; stop and review billing")
    def generate(self,role,system,user,context):
        if role!="builder":raise ModelError("OpenRouter adapter is restricted to builder")
        model=self.config["models"][role]
        if self.config.get("paid_models",{}).get("enabled") is not True:
            raise ModelError("OpenRouter spending is disabled; approve a total cap first")
        if len(system)+len(user)>self.config["max_input_characters"]:raise ModelError("Model input exceeds configured bound")
        if not self.keys.get("OPENROUTER_API_KEY"):raise ModelError("Missing credential for builder")
        pool=[model["id"],*model.get("fallback_ids",[])]
        if len(pool)!=2 or len(set(pool))!=2:raise ModelError("Exactly two distinct OpenRouter builder models are required")
        last_error=None
        for index,model_id in enumerate(pool):
            if (self.records.root/".state"/("STOP-"+context["run_id"])).exists():raise ModelError("Run kill switch is active")
            reserved,order_key=self.reserve(system,user,context)
            start=time.monotonic();usage={};text="";reported=None;actual_model=model_id;status="failed";reason=None
            try:
                ceiling=model["price_ceiling_per_million"]
                body={"model":model_id,"messages":[{"role":"system","content":system},{"role":"user","content":user}],
                    "temperature":0.1,"max_tokens":self.config["max_output_tokens"],"stream":False,
                    "response_format":{"type":"json_object"},"provider":{"require_parameters":True,
                    "max_price":{"prompt":ceiling["input"],"completion":ceiling["output"],"request":0}},"usage":{"include":True}}
                if model_id.startswith("deepseek/"):body["reasoning"]={"enabled":False}
                response=requests.post("https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":"Bearer "+self.keys["OPENROUTER_API_KEY"],"Content-Type":"application/json"},
                    json=body,timeout=self.config["model_timeout_seconds"])
                if response.status_code!=200:
                    if response.status_code in (404,408,429,500,502,503,504):
                        reason="provider_http_"+str(response.status_code);last_error=ModelError(reason);continue
                    raise ModelError("OpenRouter HTTP "+str(response.status_code)+"; no fallback for authentication, payment or invalid-request errors")
                try:data=response.json()
                except ValueError:raise StructuredOutputError("response:invalid_json_envelope") from None
                if not isinstance(data,dict):raise StructuredOutputError("response:invalid_json_envelope")
                usage=data.get("usage",{})
                if not isinstance(usage,dict):raise StructuredOutputError("response:invalid_usage_object")
                reported=usage.get("cost")
                actual_model=data.get("model")
                if actual_model not in pool:raise ModelError("OpenRouter returned an unapproved model")
                try:
                    choice=data["choices"][0];text=choice["message"].get("content") or ""
                except (KeyError,IndexError,TypeError,AttributeError):raise StructuredOutputError("response:missing_completion") from None
                if not isinstance(text,str):raise StructuredOutputError("response:completion_must_be_text")
                private=self.records.root/".state"/"model-responses";private.mkdir(parents=True,exist_ok=True)
                (private/(fingerprint([context,model_id,time.time_ns()])+".json")).write_text(json.dumps(self.records.clean({"role":role,"model":actual_model,"text":text,"usage":usage})),encoding="utf-8")
                if choice.get("finish_reason")=="length":raise StructuredOutputError("response:truncated_output")
                try:result=parse_json(text)
                except (ValueError,ModelError):raise StructuredOutputError("response:invalid_json_object") from None
                status="ok";return result
            except StructuredOutputError as exc:
                reason=str(exc);last_error=exc
            except (requests.Timeout,requests.ConnectionError):
                reason="provider_network_error";last_error=ModelError(reason)
            except ModelError as exc:
                reason=str(exc);raise
            finally:
                settlement_error=None
                try:self.settle(reserved,reported,order_key)
                except ModelError as exc:
                    settlement_error=exc;status="failed";reason=str(exc)
                self.records.stage(context,role,start,status,harness="json-code-generator",model=actual_model,provider="openrouter",
                    requested_model=model_id,backup=actual_model==pool[1],fallback_reason=str(last_error) if index>0 and last_error else reason,
                    usage={"input_tokens":usage.get("prompt_tokens"),"output_tokens":usage.get("completion_tokens"),"cached_tokens":(usage.get("prompt_tokens_details") or {}).get("cached_tokens")},
                    cost_usd=reported,cost_basis="OpenRouter reported usage.cost" if reported is not None else "unknown; conservative reservation retained",
                    reserved_usd=float(reserved),prompt_sha256=fingerprint([system,user]),response_sha256=fingerprint(text),error_type=reason,request_attempts=1)
                if settlement_error:raise settlement_error
        if isinstance(last_error,StructuredOutputError):raise last_error
        raise ModelError("Primary and backup OpenRouter builders unavailable") from None
