"""Small model adapter. Provider errors are redacted; no silent paid fallback."""
import json, random, threading, time
from collections.abc import Mapping
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import requests
from harness.store import fingerprint

class ModelError(RuntimeError):pass
class StructuredOutputError(ModelError):pass
class ModelTransientError(ModelError):pass
class ModelTimeoutError(ModelTransientError):pass
class ModelTransportError(ModelTransientError):pass

def retry_after_seconds(value,now=None):
    """Parse HTTP Retry-After seconds or HTTP-date; return None when invalid."""
    if value is None:return None
    raw=str(value).strip()
    if not raw:return None
    try:seconds=int(raw)
    except ValueError:
        try:
            target=parsedate_to_datetime(raw)
            if target.tzinfo is None:target=target.replace(tzinfo=timezone.utc)
            current=now if now is not None else datetime.now(timezone.utc)
            if current.tzinfo is None:current=current.replace(tzinfo=timezone.utc)
            seconds=int((target-current).total_seconds())
        except (TypeError,ValueError,OverflowError):return None
    return max(0,seconds)

def gemini_json_parameters(output_schema=None):
    """Build Gemini generateContent JSON settings from the current operation schema.

    Keep the structural subset useful for generation. Length, numeric and array
    bounds stay in the host schema: Gemini expands some of these into a large
    decoding grammar, and the host validator remains authoritative for them.
    """
    def convert(node):
        if not isinstance(node,dict):return node
        allowed={"type","properties","required","items","enum","description","title","format",
                 "additionalProperties","prefixItems","anyOf","oneOf"}
        result={}
        for key,value in node.items():
            if key not in allowed:continue
            target="anyOf" if key=="oneOf" else key
            if key=="properties" and isinstance(value,dict):result[target]={name:convert(child) for name,child in value.items()}
            elif key in ("items","additionalProperties") and isinstance(value,dict):result[target]=convert(value)
            elif key in ("anyOf","oneOf","prefixItems") and isinstance(value,list):result[target]=[convert(child) for child in value]
            else:result[target]=value
        return result
    parameters={"responseMimeType":"application/json"}
    if output_schema is not None:
        if not isinstance(output_schema,dict):raise ModelError("Gemini structured output requires an object schema")
        parameters["responseJsonSchema"]=convert(output_schema)
        return parameters,"gemini_json_schema"
    return parameters,"gemini_json"

def nvidia_structured_parameters(model, output_schema=None):
    """Return only the NVIDIA output controls explicitly configured for a route.

    Hosted NVIDIA endpoints are not assumed to share self-hosted NIM features.
    """
    capability=model.get("structured_output",{})
    if capability is None:capability={}
    if not isinstance(capability,dict):raise ModelError("NVIDIA structured-output capability must be an object")
    mode=capability.get("mode","prompt_only")
    if mode=="prompt_only":return {},mode
    if mode=="json_object":return {"response_format":{"type":"json_object"}},mode
    if mode=="json_schema":
        if not isinstance(output_schema,dict):raise ModelError("NVIDIA JSON Schema mode requires the operation schema")
        return {"response_format":{"type":"json_schema","json_schema":{
            "name":capability.get("schema_name","factory_output"),"strict":False,"schema":output_schema}}},mode
    if mode=="guided_json":
        if capability.get("endpoint_kind")!="self_hosted_nim":
            raise ModelError("NVIDIA guided_json is restricted to an explicitly configured self-hosted NIM endpoint")
        if not isinstance(output_schema,dict):raise ModelError("NVIDIA guided_json mode requires the operation schema")
        return {"nvext":{"guided_json":output_schema}},mode
    raise ModelError("Unsupported NVIDIA structured-output mode")

def parse_json(text):
    text=text.strip()
    if text.startswith("```"):
        if "\n" not in text or not text.endswith("```"):raise StructuredOutputError("response:invalid_markdown_fence")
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
    def generate(self, role, system, user, context, output_schema=None, max_output_tokens=None, timeout_seconds=None,max_http_attempts=None):
        model=self.config["models"][role]
        if model.get("provider")=="openrouter":
            from harness.factory_openrouter import OpenRouterBuilder
            return OpenRouterBuilder(self.config,self.keys,self.store,self.records).generate(role,system,user,context)
        if len(user)+len(system)>self.config["max_input_characters"]:
            raise ModelError("Model input exceeds configured bound; narrow discovery/context")
        configured_output=int(self.config["max_output_tokens"])
        output_limit=min(configured_output,int(max_output_tokens)) if max_output_tokens is not None else configured_output
        configured_timeout=float(self.config["model_timeout_seconds"])
        request_timeout=min(configured_timeout,float(timeout_seconds)) if timeout_seconds is not None else configured_timeout
        if output_limit<1 or request_timeout<=0:raise ModelError("Invalid per-request model bound")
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
        usage={};status="failed";text="";error=None;failure_category=None;finish_reason=None;request_attempts=0;provider_status=None
        attempt_receipts=[]
        structured_mode="prompt_only"
        try:
            headers={"Content-Type":"application/json"}
            if model["provider"]=="gemini":
                structured_parameters,structured_mode=gemini_json_parameters(output_schema)
                headers["x-goog-api-key"]=self.keys[model["key_env"]]
                url=model["base_url"].rstrip("/")+"/models/"+model["id"]+":generateContent"
                body={"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":"user","parts":[{"text":user}]}],
                      "generationConfig":{"maxOutputTokens":output_limit,**structured_parameters}}
            else:
                headers["Authorization"]="Bearer "+self.keys[model["key_env"]]
                url=model["base_url"].rstrip("/")+"/chat/completions"
                body={"model":model["id"],"messages":[{"role":"system","content":system},{"role":"user","content":user}],
                      "temperature":0.1,"max_tokens":output_limit,"stream":False}
                if model["provider"]=="nvidia":
                    body["chat_template_kwargs"]={"enable_thinking":False}
                    structured_parameters,structured_mode=nvidia_structured_parameters(model,output_schema)
                    body.update(structured_parameters)
                else:structured_mode="prompt_only"
            # Bounded transport retries; daily quota errors stop rather than spin.
            request_attempts=0
            http_limit=min(3,max(1,int(max_http_attempts))) if max_http_attempts is not None else 3
            for attempt in range(http_limit):
                if attempt:
                    with self.lock:
                        retry_quota=self.store.get("model_budget",order_key)
                        if retry_quota["calls"]>=self.config["max_model_calls_per_order"]:raise ModelError("Per-order HTTP request budget exhausted")
                        retry_quota["calls"]+=1;self.store.put("model_budget",order_key,retry_quota)
                request_attempts+=1;attempt_start=time.monotonic()
                response=requests.post(url,headers=headers,json=body,timeout=request_timeout)
                provider_status=response.status_code
                raw_headers=getattr(response,"headers",{})
                header_items=raw_headers.items() if isinstance(raw_headers,Mapping) else ()
                response_headers={str(k).lower():str(v)[:200] for k,v in header_items
                    if str(k).lower() in {"retry-after","date","server","via","x-request-id","request-id","x-goog-request-id"}}
                receipt={"attempt":request_attempts,"status":response.status_code,
                    "elapsed_ms":round((time.monotonic()-attempt_start)*1000),"headers":response_headers}
                attempt_receipts.append(receipt)
                retryable=response.status_code in (500,502,503,504)
                retry_after=retry_after_seconds(response.headers.get("Retry-After"))
                if response.status_code==429:
                    retryable=retry_after is not None and retry_after<=30
                if retryable and attempt+1<http_limit:
                    if retry_after is not None:
                        if retry_after>30:break
                        delay=retry_after+random.uniform(0.0,min(1.0,max(0.1,retry_after*0.1)))
                    elif response.status_code==429:
                        break
                    else:
                        ceiling=min(8.0,2.0**(attempt+1))
                        delay=random.uniform(ceiling*0.5,ceiling)
                    receipt["retry_in_seconds"]=round(delay,3)
                    time.sleep(delay);continue
                break
            if response.status_code!=200:
                if response.status_code in (500,502,503,504):
                    raise ModelTransientError("Provider HTTP "+str(response.status_code)+" (transient)")
                raise ModelError("Provider HTTP "+str(response.status_code)+"; inspect provider dashboard, not secret-bearing raw output")
            try:data=response.json()
            except (ValueError,TypeError):raise StructuredOutputError("response:invalid_provider_envelope") from None
            if not isinstance(data,dict):raise StructuredOutputError("response:invalid_provider_envelope")
            if model["provider"]=="gemini":
                try:
                    candidate=data["candidates"][0];finish_reason=candidate.get("finishReason")
                    parts=candidate["content"]["parts"]
                except (KeyError,IndexError,TypeError):raise StructuredOutputError("response:missing_completion") from None
                if not isinstance(parts,list):raise StructuredOutputError("response:invalid_content_parts")
                text="".join(p.get("text","") for p in parts if isinstance(p,dict) and not p.get("thought"))
                raw=data.get("usageMetadata",{})
                usage={"input_tokens":raw.get("promptTokenCount"),"output_tokens":raw.get("candidatesTokenCount"),
                       "reasoning_tokens":raw.get("thoughtsTokenCount",0),"cached_tokens":raw.get("cachedContentTokenCount",0)} if isinstance(raw,dict) else {}
            else:
                try:
                    choice=data["choices"][0];message=choice["message"];finish_reason=choice.get("finish_reason")
                except (KeyError,IndexError,TypeError):raise StructuredOutputError("response:missing_completion") from None
                if not isinstance(message,dict):raise StructuredOutputError("response:invalid_message")
                text=message.get("content")
                raw=data.get("usage",{})
                usage={"input_tokens":raw.get("prompt_tokens"),"output_tokens":raw.get("completion_tokens"),
                       "cached_tokens":(raw.get("prompt_tokens_details") or {}).get("cached_tokens")} if isinstance(raw,dict) else {}
            if not isinstance(text,str) or not text.strip():raise StructuredOutputError("response:empty_content")
            private=self.records.root/".state"/"model-responses"
            private.mkdir(parents=True,exist_ok=True)
            (private/(fingerprint([context,role,time.time_ns()])+".json")).write_text(json.dumps(self.records.clean({"role":role,"text":text,"finish_reason":finish_reason,"usage":usage})),encoding="utf-8")
            if finish_reason in ("length","MAX_TOKENS"):raise StructuredOutputError("response:truncated_output; return a concise complete implementation")
            try:output=parse_json(text)
            except (ValueError,ModelError):raise StructuredOutputError("response:invalid_json_object") from None
            try:json.loads(text.strip())
            except json.JSONDecodeError:
                self.records.append("evidence","factory-response-normalizations.jsonl",{**context,"role":role,"response_sha256":fingerprint(text),"normalization":"Accepted one complete JSON object with a trailing quote or Markdown fence; no content edited"})
            status="ok";return output
        except Exception as exc:
            error=type(exc).__name__
            if isinstance(exc,requests.Timeout) or isinstance(exc,ModelTimeoutError):failure_category="timeout"
            elif isinstance(exc,requests.RequestException):failure_category="transport_error"
            elif isinstance(exc,ModelTransportError):failure_category="transport_error"
            elif isinstance(exc,ModelTransientError):failure_category="transient_provider"
            elif isinstance(exc,StructuredOutputError):failure_category="invalid_or_truncated_response"
            elif provider_status is not None and provider_status!=200:failure_category="provider_rejection"
            elif isinstance(exc,ModelError):failure_category="model_configuration_or_budget"
            else:failure_category="response_processing_error"
            if isinstance(exc,requests.Timeout):raise ModelTimeoutError("Provider request timed out ("+type(exc).__name__+")") from None
            if isinstance(exc,requests.ConnectionError):raise ModelTransportError("Provider connection failed") from None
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
                structured_output_mode=structured_mode,
                failure_category=failure_category,request_timeout_seconds=request_timeout,output_token_limit=output_limit,
                output_schema_sha256=fingerprint(output_schema) if output_schema is not None else None,
                provider_status=provider_status,prompt_sha256=fingerprint([system,user]),
                response_sha256=fingerprint(text),error_type=error,finish_reason=finish_reason,request_attempts=request_attempts,
                attempt_receipts=attempt_receipts,
                request_id=fingerprint([context,role,start])[:20],input_characters=len(system)+len(user),
                estimated_input_tokens=(len(system)+len(user)+3)//4,output_characters=len(text),
                time_to_first_token_ms=None,streaming=False)
