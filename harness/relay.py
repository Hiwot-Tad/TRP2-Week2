"""Factory v1 Relay worker for Wednesday. Scoped credentials never enter evidence."""
import json,sys,time,threading,concurrent.futures,queue,subprocess,shutil
from pathlib import Path
from datetime import datetime,timezone
from harness.mcp_client import MCP,unwrap
from harness.store import Store,fingerprint
from harness.app import RefundDesk
from harness.world import World
ROOT=Path(__file__).resolve().parents[1]
class Relay:
 def __init__(self,registration):
  self.config=json.loads(Path(registration).read_text(encoding='utf-8-sig'));self.store=Store(ROOT/'.state/state.sqlite3');self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=12);self.active=set();self.lock=threading.RLock();self.reply_clients=queue.Queue();self.apps={};self.business_locks={}
 def client(self):
  c=MCP(self.config['connect']['mcp_url'],self.config['relay_key']);c.initialize();return c
 def log(self,kind,record,folder='evidence',name='relay-events.jsonl'):
  directory=ROOT/folder;directory.mkdir(parents=True,exist_ok=True)
  with self.lock,(directory/name).open('a',encoding='utf-8') as f:f.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'kind':kind,**record})+'\n')
 def key(self,run_id,order_id):return str(run_id or 'contract')+':'+str(order_id)
 def order(self,run_id,order_id):
  key=self.key(run_id,order_id);record=self.store.get('orders',key)
  if record:return key,record
  legacy=self.store.get('orders',order_id)
  if legacy and legacy.get('run_id')==run_id:self.store.put('orders',key,legacy);return key,legacy
  return key,None
 def product(self,run_id,product_id):return self.store.get('products',self.key(run_id,product_id))
 def app(self,run_id,product_id):
  key=self.key(run_id,product_id)
  with self.lock:
   if key not in self.apps:
    order=next(v for v in self.store.all('orders').values() if v.get('run_id')==run_id and v['product_id']==product_id and v['args'].get('kind')=='new_product')
    self.apps[key]=RefundDesk(order['args']['world'],run_id,self.store)
   return self.apps[key]
 def dispatch(self,tool,args,run_id):
  if tool=='describe':return {'contract_version':'1','name':'Hiwot Verified Delivery Harness','version':'0.3.0','repo_url':'https://github.com/Hiwot-Tad/TRP2-Week2','harnesses':['python-deterministic-wednesday'],'models':[]}
  if tool=='submit_order':
   run_id=run_id or args.get('run_id');key,existing=self.order(run_id,args['order_id'])
   if existing:return existing['acceptance']
   product=args.get('product_id') or ('halden-'+fingerprint([run_id,args['order_id']])[:12]);answer={'accepted':True,'product_id':product,'message':'Order accepted for background discovery, checks and release.'}
   state={'state':'queued','stage':'analyse','note':'Accepted','release':None,'acceptance':answer,'args':args,'product_id':product,'run_id':run_id}
   self.store.first('orders',key,state);self.pool.submit(self.build,key);return answer
  if tool=='order_status':
   _,record=self.order(run_id,args['order_id'])
   if not record:return {'state':'failed','stage':'lookup','note':'Unknown order'}
   result={k:record[k] for k in ['state','stage','note'] if record.get(k) is not None}
   if record.get('release'):result['release']=record['release'].get('version') if isinstance(record['release'],dict) else record['release']
   return result
  if tool=='deliver':
   key=self.key(run_id,args['request_id'])
   with self.lock:lock=self.business_locks.setdefault(key,threading.RLock())
   with lock:
    cached=self.store.get('deliveries',key)
    if cached:return cached
    product=self.product(run_id,args['product_id'])
    if not product:
     if run_id:raise ValueError('product_not_live')
     answer={'request_id':args['request_id'],'status':'handled','served_by_version':'contract-fixture','summary':'Contract check; no business effects.'}
    else:
     started=time.monotonic();version=product['version'];result=self.app(run_id,args['product_id']).handle(args,version)
     answer={'request_id':args['request_id'],'status':result['status'],'served_by_version':version,'summary':result['summary'][:1000]}
     self.log('delivery',{'run_id':run_id,'product_id':args['product_id'],'request_id':args['request_id'],'delivery_kind':args['kind'],'virtual_now':args['virtual_now'],'payload':args.get('payload'),'response':answer,'elapsed_ms':round((time.monotonic()-started)*1000)},'deliveries',str(run_id)+'.jsonl')
    return self.store.first('deliveries',key,answer)
  raise ValueError('unsupported_tool')
 def progress(self,key,state,stage,note):
  record=self.store.get('orders',key);record.update(state=state,stage=stage,note=note);self.store.put('orders',key,record);return record
 def snapshot(self,record,version):
  from harness.policy import POLICY_V1,POLICY_V2
  repo=ROOT/'products'/'halden-trail';repo.mkdir(parents=True,exist_ok=True)
  if not (repo/'.git').exists():subprocess.run(['git','init','-b','main',str(repo)],check=True,capture_output=True)
  for name in ['policy.py','app.py','world.py','store.py','mcp_client.py']:
   (repo/name).write_bytes((ROOT/'harness'/name).read_bytes())
  policy=POLICY_V2 if version=='1.1.0' else POLICY_V1
  mold={'client':'Halden Trail','version':version,'rules':policy,'run_id':record['run_id'],'order_id':record['args']['order_id'],'request_text':record['args']['request_text'],'defaults':[{'decision':'Existing tickets retain the policy version selected when first opened.','reason':'The brief applies changes to newly opened tickets.'},{'decision':'No LLM used for Wednesday delivery decisions.','reason':'Known worked case; deterministic rules and conservative text interpretation.'}],'limits':['Wednesday app is stood up from agent-authored source; no general autonomous builder yet.','Single-process immutable policy switch, not independent blue-green processes.'],'conversation_source':'conversations/'+record['run_id']+'.jsonl'}
  mold['parser_defaults']=[{'decision':'Generic affirmative return defaults to refund; late returns still require a credit/exchange choice.','basis':'R1 and the supplied routine-return examples; marked Wednesday default.'},{'decision':'Gift return with no stated wear or condition conflict is treated as eligible for credit.','basis':'Worked example E7; not a general-product assumption.'},{'decision':'Defect report without misuse is treated as normal use.','basis':'Worked defect examples; uncertainty is disclosed in ticket notes.'}]
  mold['currency_source']='USD and US Eastern per the supplied Halden Trail world description.'
  (repo/'MOLD.json').write_text(json.dumps(mold,indent=2),encoding='utf-8')
  (repo/'README.md').write_text('Wednesday Halden Trail app source snapshot. Generated by the harness; actual policy and service logic are copied from the agent-authored Wednesday implementation. Runtime lives in the Relay worker. No personal credentials belong here.\n',encoding='utf-8')
  subprocess.run(['git','-C',str(repo),'add','.'],check=True,capture_output=True)
  subprocess.run(['git','-C',str(repo),'commit','--allow-empty','-m','Order '+record['args']['order_id']+' / run '+record['run_id']+' / release '+version],check=True,capture_output=True)
  return subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
 def discover(self,record):
  run_id=record['run_id'];key='discovery:'+run_id
  if self.store.get('milestones',key):return
  factory=World(record['args']['world'],run_id,self.store,practice=True)
  questions=[('rosa','How do you measure success?'),('rosa','Which tickets should come to your team?'),('tomas','Which refunds need your approval? What is the exact limit?'),('tomas','How do we prevent repeat refunds and cap payments?'),('tomas','How should shipping and label fees be handled?'),('ivy','What is the return window, including day 30?'),('ivy','How do we handle late returns?'),('ivy','How do we handle defects?'),('ivy','What is the final-sale rule?'),('ivy','What is the deduction for missing parts?'),('ivy','How do gift recipients receive their return value?'),('ivy','What if the customer has no order number or matching email?'),('ivy','How do we value a returned kit part?'),('ivy','How should replies read?'),('sam','Are the services and payments in test mode?'),('sam','What errors should we expect?'),('sam','Can events arrive twice or be duplicated?'),('sam','How should idempotency keys be used?'),('sam','Where should approval requests be posted?'),('sam','How do refund settlement webhooks reach the app?')]
  for number,(persona,q) in enumerate(questions):
   cache_key=run_id+':question:'+str(number)
   answer=self.store.get('discovery_answers',cache_key)
   if answer is None:
    answer=factory.call('ask_person',{'persona_id':persona,'question':q});self.store.put('discovery_answers',cache_key,answer)
    self.log('discovery',{'run_id':run_id,'order_id':record['args']['order_id'],'persona_id':persona,'question':q,'answer':answer},'conversations',run_id+'.jsonl')
  self.store.put('milestones',key,{'questions':len(questions),'recorded':True})
 def build(self,key):
  record=self.store.get('orders',key);args=record['args'];world=args.get('world') or {};run_id=record['run_id'];start=time.monotonic()
  if not str(world.get('mcp_url','')).startswith('https://'):
   record.update(state='live',stage='live',note='Contract fixture; no app actions',release={'version':'contract-fixture'});self.store.put('orders',key,record);return
  try:
   self.progress(key,'discovering','discovery','Client rules and defaults recorded')
   if args['kind']=='new_product':
    self.discover(record)
    while not (ROOT/'.state/ready-to-release').exists():time.sleep(1)
    version='1.0.0'
   else:
    version='1.1.0';factory=World(world,run_id,self.store,practice=True)
    for persona,q in [('rosa','Please confirm the holiday return window and which newly opened tickets use the change.'),('tomas','Please confirm the new approval threshold and late store-credit bonus after the label fee.')]:
     answer=factory.call('ask_person',{'persona_id':persona,'question':q});self.log('discovery',{'run_id':run_id,'order_id':args['order_id'],'persona_id':persona,'question':q,'answer':answer},'conversations','changes.jsonl')
   self.progress(key,'testing','evaluate','Running deterministic policy and duplicate-handling checks')
   check=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],cwd=ROOT,capture_output=True,text=True,timeout=45)
   self.log('gate',{'run_id':run_id,'order_id':args['order_id'],'returncode':check.returncode,'output':check.stderr[-6000:]})
   if check.returncode:raise ValueError('gate_failed')
   commit=self.snapshot(record,version)
   self.progress(key,'deploying','release','Preparing immutable policy version and switching live pointer')
   release={'product_id':record['product_id'],'version':version,'commit_sha':commit,'notes':'Wednesday deterministic app. Agent-authored source and verified local snapshot; product repository not yet published.'}
   with self.lock:self.store.put('products',self.key(run_id,record['product_id']),release)
   record.update(state='live',stage='live',note='Version '+version+' is live',release=release);self.store.put('orders',key,record)
   factory=World(world,run_id,self.store,practice=True)
   if args['kind']=='new_product':result=factory.call('mark_build_complete',{'order_id':args['order_id'],'release':release})
   else:result=factory.call('report_change_live',{'order_id':args['order_id'],'version':version,'commit_sha':commit})
   self.log('release',{'run_id':run_id,'order_id':args['order_id'],'release':release,'result':result})
   self.log('stage',{'run_id':run_id,'product_id':record['product_id'],'stage':'stand-up-and-check','harness':'python-deterministic-wednesday','model':None,'model_calls':0,'tokens':0,'runtime_model_cost_usd':0,'elapsed_ms':round((time.monotonic()-start)*1000),'outcome':'live','commit_sha':commit},'ledger','stages.jsonl')
  except Exception as exc:
   self.progress(key,'failed','build',type(exc).__name__+': '+str(exc)[:120]);self.log('build_error',{'order_id':args['order_id'],'error_type':type(exc).__name__,'code':str(exc)[:150]})
 def webhook(self,item):
  run_id=item.get('run_id');body=item.get('body') or {};event_type=item.get('type') or body.get('type');payload=body.get('data',body.get('payload',body))
  event_id=payload.get('event_id') or item.get('webhook_id') or item['message_id'];key=self.key(run_id,str(event_type)+':'+str(event_id))
  if self.store.get('webhook_events',key) is not None:return {}
  products=[v for k,v in self.store.all('products').items() if k.startswith(str(run_id)+':')]
  if not products:raise ValueError('webhook_product_missing')
  product=products[0];result=self.app(run_id,product['product_id']).handle({'kind':event_type,'payload':payload,'virtual_now':payload.get('virtual_now')},product['version'])
  if result.get('status')=='deferred':raise ValueError('webhook_pending')
  self.store.first('webhook_events',key,result);self.log('webhook',{'run_id':run_id,'event_type':event_type,'event_id':event_id,'payload':payload,'result':result});return {}
 def send_reply(self,client,mid,output):
  # A failed response transport is not a failed business operation. Resend the
  # identical saved result; never replace it with a processing_failed answer.
  for attempt in range(3):
   try:
    result=unwrap(client.call('endpoint_reply',{'message_id':mid,'output':output}))
    self.log('reply',{'message_id':mid,'result':result});return True
   except Exception as exc:
    self.log('reply_retry',{'message_id':mid,'attempt':attempt,'error_type':type(exc).__name__})
    if attempt<2:time.sleep(0.5*(attempt+1))
  self.log('reply_unconfirmed',{'message_id':mid});return False
 def handle(self,item):
  mid=item['message_id'];client=self.reply_clients.get()
  try:
   cache=self.store.get('messages',mid)
   if cache is None:
    kind=item.get('kind');tool=item.get('tool');args=item.get('args') or {};self.store.put('inbox',mid,item)
    self.log('message',{'message_id':mid,'run_id':item.get('run_id'),'kind_value':kind,'tool':tool,'argument_keys':list(args),'request_id':args.get('request_id'),'order_id':args.get('order_id')})
    if kind in ['call','health']:cache=self.dispatch(tool,args,item.get('run_id'))
    elif kind=='probe':cache={'status':200,'body':{'ok':True}}
    elif kind=='webhook':cache=self.webhook(item)
    else:raise ValueError('unsupported_kind')
    cache=self.store.first('messages',mid,cache)
   self.send_reply(client,mid,cache)
  except Exception as exc:
   self.log('error',{'message_id':mid,'error_type':type(exc).__name__,'message':str(exc)[:200] if isinstance(exc,ValueError) else 'Scoped-token details omitted.'})
   try:client.call('endpoint_reply',{'message_id':mid,'error':{'code':'processing_failed','message':'Processing failed; safe retry uses the same action keys.'}})
   except Exception:pass
  finally:
   self.reply_clients.put(client)
   with self.lock:self.active.discard(mid)
 def run(self):
  client=self.client()
  for _ in range(6):self.reply_clients.put(self.client())
  self.log('connected',{'agent_id':self.config['id']})
  for key,record in list(self.store.all('orders').items()):
   if record.get('run_id') and record.get('state') in ['queued','discovering']:
    scoped=self.key(record['run_id'],record['args']['order_id'])
    if scoped!=key:self.store.first('orders',scoped,record)
  seen=set()
  for key,record in self.store.all('orders').items():
   if ':' in key and record.get('run_id') and record.get('state') in ['queued','discovering'] and key not in seen:seen.add(key);self.pool.submit(self.build,key)
  while True:
   try:
    result=unwrap(client.call('endpoint_inbox_next',{'wait_s':20}));item=result.get('item')
    if not item:continue
    mid=item['message_id']
    client.call('endpoint_inbox_ack',{'message_id':mid})
    with self.lock:
     if mid in self.active:continue
     self.active.add(mid)
    self.pool.submit(self.handle,item)
   except KeyboardInterrupt:break
   except Exception as exc:self.log('poll_error',{'error_type':type(exc).__name__});time.sleep(2);client=self.client()
if __name__=='__main__':Relay(sys.argv[1]).run()
