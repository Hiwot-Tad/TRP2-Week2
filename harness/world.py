"""Scoped practice/live service access with retry-safe side effects."""
import json,time,threading,requests
from datetime import datetime,timezone
from pathlib import Path
from harness.mcp_client import MCP,unwrap
from harness.store import fingerprint
ROOT=Path(__file__).resolve().parents[1]
WORLD_CALL_TIMEOUT_SECONDS=30
WORLD_RETRY_DELAYS_SECONDS=(2,4,8)
TRANSIENT_HTTP_STATUSES={408,425,429,500,502,503,504}
class ServiceError(Exception):
 def __init__(self,code):super().__init__(str(code));self.code=str(code)
class World:
 def __init__(self,world,run_id,store,practice=False):
  self.world=world;self.run_id=run_id;self.store=store;self.practice=practice;self.local=threading.local();self.lock=threading.RLock()
 def client(self):
  if not hasattr(self.local,'client'):
   self.local.client=MCP(self.world['mcp_url'],self.world['factory_token' if self.practice else 'app_token'],timeout=WORLD_CALL_TIMEOUT_SECONDS);self.local.client.initialize()
  return self.local.client
 def call(self,name,args):
  mutation='idempotency_key' in args
  key=self.run_id+':'+('practice:' if self.practice else 'live:')+str(args.get('idempotency_key'))
  if mutation:
   old=self.store.get('actions',key)
   if old is not None:return old
  for attempt in range(len(WORLD_RETRY_DELAYS_SECONDS)+1):
   start=time.monotonic()
   deadline=getattr(self.local,'deadline',None)
   if deadline and start>=deadline:raise ServiceError('delivery_deadline')
   if deadline:self.client().timeout=max(0.2,min(WORLD_CALL_TIMEOUT_SECONDS,deadline-start))
   try:
    raw=unwrap(self.client().call(name,args));data=raw.get('data',raw) if isinstance(raw,dict) else raw
    if isinstance(raw,dict) and raw.get('ok') is False:raise ServiceError((raw.get('error') or {}).get('code','world_error'))
    if isinstance(data,dict) and data.get('status')=='error':
     error=data.get('response',{}).get('error','service_error');raise ServiceError(error)
    result=data.get('response',data) if isinstance(data,dict) else data
    if isinstance(result,dict) and result.get('error'):raise ServiceError(result['error'])
    self.audit(name,args,result,attempt,start,None)
    if mutation:self.store.first('actions',key,result)
    return result
   except Exception as exc:
    code=exc.code if isinstance(exc,ServiceError) else type(exc).__name__
    self.audit(name,args,None,attempt,start,code)
    status=getattr(getattr(exc,'response',None),'status_code',None)
    transient=(isinstance(exc,(requests.exceptions.Timeout,requests.exceptions.ConnectionError)) or
               status in TRANSIENT_HTTP_STATUSES or
               any(v in str(code).lower() for v in ['unavailable','timeout','connection','503','reset','temporar']))
    if not transient or attempt>=len(WORLD_RETRY_DELAYS_SECONDS):raise
    delay=WORLD_RETRY_DELAYS_SECONDS[attempt]
    if deadline and time.monotonic()+delay>=deadline:raise ServiceError('delivery_deadline')
    time.sleep(delay)
 def audit(self,name,args,result,attempt,start,error):
  path=ROOT/'evidence'/('practice-services.jsonl' if self.practice else 'live-services.jsonl')
  record={'at':datetime.now(timezone.utc).isoformat(),'run_id':self.run_id,'tool':name,'arguments':args,'response':result,'attempt':attempt,'elapsed_ms':round((time.monotonic()-start)*1000),'error':error}
  with self.lock,path.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
 def key(self,*parts):return 'ht-'+fingerprint([self.run_id,*parts])[:48]
