"""Small model adapter. Provider errors are redacted; no silent paid fallback."""
import json, threading, time
import requests
from harness.store import fingerprint

class ModelError(RuntimeError):pass

def parse_json(text):
    text=text.strip()
    if text.startswith("```"):
        text=text.split("\n",1)[1].rsplit("```",1)[0]
    try:result=json.loads(text)
    except json.JSONDecodeError:
        result,end=json.JSONDecoder().raw_decode(text)
        if text[end:].strip() not in ('"',"'"):raise
    if not isinstance(result,dict):raise ModelError("Expected JSON object")
    return result

class Models:
    def __init__(self, config, keys, store, records):
        self.config=config;self.keys=keys;self.store=store;self.records=records
        self.lock=threading.RLock();self.last=0
    def generate(self, role, system, user, context):
        model=self.config["models"][role]
        if len(user)+len(system)>self.config["max_input_characters"]:
            raise ModelError("Model input exceeds configured bound; narrow discovery/context")
        if not self.keys.get(model["key_env"]):raise ModelError("Missing credential for "+role)
        order_key=context["run_id"]+":"+context["order_id"]
        if (self.records.root/".state"/("STOP-"+context["run_id"])).exists():
            raise ModelError("Run kill switch is active")
        with self.lock:
            quota=self.store.get("model_budget",order_key,{"calls":0,"cost_usd":0.0})
            if quota["calls"]>=self.config["max_model_calls_per_order"]:
                raise ModelError("Per-order model-call budget exhausted")
            delay=max(0,self.config["model_min_interval_seconds"]-(time.monotonic()-self.last))
            if delay:time.sleep(delay)
            quota["calls"]+=1;self.store.put("model_budget",order_key,quota)
            self.last=time.monotonic()
        start=time.monotonic()
        usage={};status="failed";text="";error=None;finish_reason=None;request_attempts=0
        try:
            headers={"Content-Type":"application/json"}
            if model["provider"]=="gemini":
                headers["x-goog-api-key"]=self.keys[model["key_env"]]
                url=model["base_url"].rstrip("/")+"/models/"+model["id"]+":generateContent"
                body={"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":"user","parts":[{"text":user}]}],
                      "generationConfig":{"responseMimeType":"application/json","maxOutputTokens":self.config["max_output_tokens"]}}
            else:
                headers["Authorization"]="Bearer "+self.keys[model["key_env"]]
                url=model["base_url"].rstrip("/")+"/chat/completions"
                body={"model":model["id"],"messages":[{"role":"system","content":system},{"role":"user","content":user}],
                      "temperature":0.1,"max_tokens":self.config["max_output_tokens"],"stream":False}
                if model["provider"]=="nvidia":body["chat_template_kwargs"]={"enable_thinking":False}
            # At most one short retry; daily quota errors stop rather than spin.
            request_attempts=0
            for attempt in range(3):
                if attempt:
                    with self.lock:
                        retry_quota=self.store.get("model_budget",order_key)
                        if retry_quota["calls"]>=self.config["max_model_calls_per_order"]:raise ModelError("Per-order HTTP request budget exhausted")
                        retry_quota["calls"]+=1;self.store.put("model_budget",order_key,retry_quota)
                request_attempts+=1
                response=requests.post(url,headers=headers,json=body,timeout=self.config["model_timeout_seconds"])
                if response.status_code in (502,503,504) and attempt<2:
                    time.sleep(2*(attempt+1));continue
                if response.status_code==429 and attempt<2:
                    wait=response.headers.get("Retry-After","")
                    if wait.isdigit() and int(wait)<=30:
                        time.sleep(max(1,int(wait)));continue
                break
            if response.status_code!=200:
                raise ModelError("Provider HTTP "+str(response.status_code)+"; inspect provider dashboard, not secret-bearing raw output")
            data=response.json()
            if model["provider"]=="gemini":
                text="".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
                raw=data.get("usageMetadata",{})
                usage={"input_tokens":raw.get("promptTokenCount"),"output_tokens":raw.get("candidatesTokenCount"),
                       "reasoning_tokens":raw.get("thoughtsTokenCount",0),"cached_tokens":raw.get("cachedContentTokenCount",0)}
            else:
                finish_reason=data["choices"][0].get("finish_reason")
                text=data["choices"][0]["message"].get("content") or ""
                raw=data.get("usage",{})
                usage={"input_tokens":raw.get("prompt_tokens"),"output_tokens":raw.get("completion_tokens"),
                       "cached_tokens":raw.get("prompt_tokens_details",{}).get("cached_tokens")}
            private=self.records.root/".state"/"model-responses"
            private.mkdir(parents=True,exist_ok=True)
            (private/(fingerprint([context,role,time.time_ns()])+".json")).write_text(json.dumps(self.records.clean({"role":role,"text":text,"finish_reason":finish_reason,"usage":usage})),encoding="utf-8")
            if finish_reason=="length":raise ModelError("Model output truncated; reduce requested implementation or increase output allowance")
            output=parse_json(text)
            try:json.loads(text.strip())
            except json.JSONDecodeError:
                self.records.append("evidence","factory-response-normalizations.jsonl",{**context,"role":role,"response_sha256":fingerprint(text),"normalization":"Accepted one complete JSON object with a trailing quote or Markdown fence; no content edited"})
            status="ok";return output
        except Exception as exc:
            error=type(exc).__name__
            if isinstance(exc,ModelError):raise
            raise ModelError("Model response could not be decoded; "+error) from None
        finally:
            cost=None
            if usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
                ip=model.get("input_per_million");op=model.get("output_per_million")
                if ip is not None and op is not None:
                    billed_output=usage["output_tokens"]+(usage.get("reasoning_tokens",0) if model["provider"]=="gemini" else 0)
                    cost=(usage["input_tokens"]*ip+billed_output*op)/1000000
            with self.lock:
                q=self.store.get("model_budget",order_key,{"calls":0,"cost_usd":0.0})
                if cost is not None:q["cost_usd"]+=cost
                self.store.put("model_budget",order_key,q)
            self.records.stage(context,role,start,status,harness="json-code-generator",model=model["id"],
                provider=model["provider"],usage=usage,cost_usd=cost,
                cost_basis="configured verified free route" if cost==0 else "configured provider prices",
                prompt_sha256=fingerprint([system,user]),response_sha256=fingerprint(text),error_type=error,finish_reason=finish_reason,request_attempts=request_attempts)
