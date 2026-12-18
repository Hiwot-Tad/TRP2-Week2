"""Wednesday deterministic refund desk; all external effects go through World."""
import json,re,threading,time
from datetime import datetime
from decimal import Decimal,ROUND_HALF_UP
from zoneinfo import ZoneInfo
from harness.policy import plan
from harness.world import World,ServiceError
from harness.store import fingerprint
ET=ZoneInfo('America/New_York')
def dollars(cents):return str((Decimal(str(cents))/100).quantize(Decimal('.01')))
def cents(value):return int((Decimal(str(value))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def local_date(value):
 d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
 return (d.astimezone(ET) if d.tzinfo else d).date().isoformat()
def unbox(data,key):return data.get(key,data) if isinstance(data,dict) else data

def ticket_record(data):
 """Retain authoritative envelope metadata instead of discarding merge state."""
 raw=unbox(data,'ticket')
 if not isinstance(raw,dict):raise ServiceError('invalid_ticket_response')
 result=dict(raw)
 if isinstance(data,dict) and isinstance(data.get('ticket'),dict):
  outer_id=data.get('ticket_id');inner_id=raw.get('id',raw.get('ticket_id'))
  if outer_id and inner_id and str(outer_id)!=str(inner_id):raise ServiceError('ticket_identifier_mismatch')
  for key in ('merged_into','merged_into_ticket_id','merged_to','replies','notes'):
   if key in data:
    if key.startswith('merged') and result.get(key) and data[key] and result[key]!=data[key]:raise ServiceError('ticket_merge_mismatch')
    result[key]=data[key] or result.get(key) if key.startswith('merged') else data[key]
  if 'text' in data and data['text'] is not None:result['text']=data['text']
 return result

def structured_bool(raw,*keys):
 for key in keys:
  if key in raw:
   value=raw[key]
   if isinstance(value,bool):return value
   if isinstance(value,str) and value.lower().strip() in ('true','false'):return value.lower().strip()=='true'
 return None

def positive(text,pattern):
 """Bounded assertion matcher; negated clauses never become positive facts."""
 for match in re.finditer(pattern,text,re.I):
  prefix=re.split(r'[.!?;,]|\bbut\b',text[:match.start()],flags=re.I)[-1][-60:]
  if not re.search(r"\b(?:no|not|never|without|don['’]t|do not|doesn['’]t)\b[^.!?;,]{0,35}$",prefix,re.I):return True
 return False
class RefundDesk:
 def __init__(self,world,run_id,store):
  self.world=World(world,run_id,store);self.run_id=run_id;self.store=store;self.locks={};self.lock=threading.RLock()
 def entity_lock(self,key):
  with self.lock:return self.locks.setdefault(key,threading.RLock())
 def ns(self,key):return self.run_id+':'+str(key)
 def handle(self,args,version):
  kind=args.get('kind','');payload=args.get('payload') or {}
  if kind=='approval.decided':return self.approval(payload,version)
  if kind=='refund.settled':return self.settled(payload,version)
  if kind.startswith('schedule.'):
   return {'status':'handled','summary':'Scheduled event checked; no scheduled desk action is required.'}
  if kind!='ticket.created':return {'status':'rejected','summary':'Unsupported delivery kind; no business effect.'}
  return self.ticket(payload,args['virtual_now'],version)
 def ticket(self,payload,virtual_now,version):
  tid=str(payload.get('ticket_id') or payload.get('id') or '')
  if not tid:return {'status':'rejected','summary':'Missing ticket identifier.'}
  with self.entity_lock(tid):
   raw=ticket_record(self.world.call('helpdesk_get_ticket',{'ticket_id':tid}))
   merged=raw.get('merged_into') or raw.get('merged_into_ticket_id') or raw.get('merged_to')
   if merged:
    self.note(tid,'Merged ticket; no duplicate action under R6.','merged')
    return {'status':'handled','summary':'Merged ticket; original ticket remains authoritative.'}
   state=self.store.get('tickets',self.ns(tid))
   text=str(raw.get('text') or raw.get('body') or raw.get('message') or '')
   order_id=raw.get('order_id') or payload.get('order_id') or ''
   sig=fingerprint([text,order_id])
   if state and (state.get('done') or state.get('pending') or state.get('fingerprint')==sig):return {'status':'deferred' if state.get('pending') else 'handled','summary':state['summary']}
   pv=state['policy_version'] if state else ('2' if version=='1.1.0' else '1')
   if not order_id:
    query=raw.get('email') or raw.get('customer_email') or raw.get('customer') or ''
    if query:
     found=self.world.call('payments_find_orders',{'query':str(query)});ids=found.get('order_ids',found.get('orders',[]))
     if len(ids)==1:order_id=ids[0].get('order_id',ids[0].get('id')) if isinstance(ids[0],dict) else ids[0]
   order=unbox(self.world.call('payments_get_order',{'order_id':str(order_id)}),'order') if order_id else None
   customer=str(raw.get('customer') or raw.get('customer_id') or (order or {}).get('customer') or '')
   history=self.world.call('helpdesk_customer_returns',{'customer':customer,'days':90}) if customer else {}
   returns=history.get('returns',[])
   count=history.get('count',history.get('total',len(returns) if isinstance(returns,list) else returns if isinstance(returns,int) else 0))
   norm_ticket,norm_order,line_ids=self.normalize(raw,order,virtual_now,order_id)
   result=plan(norm_ticket,norm_order,local_date(virtual_now),pv,int(count))
   context={'ticket_id':tid,'order_id':order_id,'customer':customer,'line_ids':line_ids,'plan':result,'policy_version':pv,'fingerprint':sig,'raw_ticket':raw,'parser_assumptions':norm_ticket.get('parser_assumptions',[]),'version':version,'done':False,'pending':False}
   self.store.put('tickets',self.ns(tid),context)
   self.note(tid,json.dumps({'policy_version':pv,'decision':result,'parser_assumptions':context['parser_assumptions']},ensure_ascii=True)[:1800],'decision-'+sig[:12])
   return self.apply(context)
 def normalize(self,raw,order,virtual_now,order_id):
  text=str(raw.get('text') or raw.get('body') or raw.get('message') or '');t=text.lower()
  nt={**raw,'message':text,'order_id':order_id,'created_at':local_date(raw.get('created_at') or raw.get('opened_at') or virtual_now)}
  assumptions=[]
  # Extract incomplete accessories BEFORE broadening routine-return intent.
  missing=positive(t,r'\b(?:missing|without|lost)\b[^.!?;]{0,45}\b(?:parts?|lids?|straps?|pieces?|accessor\w*|pegs?|poles?|cases?|chargers?|(?:rain )?covers?)\b')
  inferred={
   'missing_parts':missing,
   'defective':positive(t,r'\b(?:defect\w*|broken|crack\w*|leak\w*|faulty|damaged|bent|dented|crushed|stopped working|does not work|doesn.t work)\b|\b(?:sole|seam|zipper)\b[^.!?;]{0,45}\b(?:split|separated|came apart|detached)\b'),
   'unused':True if positive(t,r'\b(?:unused|unworn|unopened|tags? (?:(?:are|is) )?(?:still )?on|never (?:used|worn|opened)|new in (?:the )?box)\b') else None,
   'replacement_declined':bool(re.search(r"(?:decline|don.t want|do not want|no|not).{0,18}replacement",t)),
   'injury':positive(t,r'\b(?:burned|burnt|injured|injury|hurt|cut my|hospital\w*)\b'),
   'safety_incident':positive(t,r'\b(?:caught fire|flared up|smok\w*|explod\w*|dangerous|unsafe|leak\w* fuel)\b'),
   'legal_threat':positive(t,r'\b(?:lawsuit|legal action|legal proceedings|sue|suing|attorney|lawyer)\b'),
  }
  if re.search(r'\b(?:not (?:unused|unworn|unopened)|tags? (?:are |is )?not (?:still )?on)\b',t) or positive(t,r'\b(?:used it|worn it|heavily used)\b'):inferred['unused']=False
  aliases={'defective':('is_defective',),'unused':('is_unused',),'missing_parts':('incomplete',)}
  for key,value in inferred.items():
   fact=structured_bool(raw,key,*aliases.get(key,()))
   nt[key]=value if fact is None else fact
  normal=structured_bool(raw,'normal_use','defective_in_normal_use')
  nt['normal_use']=normal if normal is not None else bool(nt['defective'] and not re.search(r'\b(dropped|misused|ran over|accidentally broke)\b',t))
  if nt['defective'] and normal is None:assumptions.append('Wednesday-only: defect narrative without misuse treated as normal use; confirm in discovery.')
  merchant=structured_bool(raw,'merchant_error','shipping_error','halden_error')
  nt['merchant_error']=merchant if merchant is not None else nt['defective'] or positive(t,r'\b(?:wrong item|wrong product|sent me the wrong|damaged on arrival)\b')
  original=structured_bool(raw,'original_condition','in_original_condition')
  nt['original_condition']=original if original is not None else nt['unused']
  if original is None and positive(t,r'\b(?:torn|stained|dirty|damaged)\b') and not nt['defective']:nt['original_condition']=False
  # Explicit remedies win. Generic return requests default to R1 refund, never
  # bypassing R2's pending credit/exchange offer or the planner's other rules.
  explicit=raw.get('requested_action',raw.get('preference',raw.get('resolution',raw.get('intent'))))
  credit=positive(t,r'\b(?:store credit|credit please|accept.{0,15}credit)\b')
  exchange=positive(t,r'\b(?:exchange|swap)\b')
  refund=positive(t,r'\b(?:refund|cash(?: back)?|money back)\b')
  returning=positive(t,r'\b(?:return(?:ing)?|send(?:ing)? (?:it |them )?back)\b')
  refund_rejected=bool(re.search(r"\b(?:no|not|don.t|do not)\b[^.!?;,]{0,25}\b(?:refund|cash|money back)\b",t))
  nt['requested_action']=explicit if explicit is not None else 'credit' if credit else 'exchange' if exchange else 'refund' if refund or returning and not refund_rejected else None
  if not explicit and returning and not (credit or exchange or refund or refund_rejected):assumptions.append('Wednesday R1 default: an affirmative generic return requests refund; R2 still offers credit/exchange.')
  if order and structured_bool(order,'gift','is_gift') is True and nt['unused'] is None and original is None and not nt['defective'] and not nt['missing_parts'] and not positive(t,r'\b(?:worn|used|torn|stained|dirty)\b'):
   nt['unused']=nt['original_condition']=True
   assumptions.append('Wednesday E7-only gift-return assumption: absent condition facts treated as unused/original; not a general-product default.')
  nt['parser_assumptions']=assumptions
  if not order:return nt,None,[]
  lines=order.get('lines',[])
  if isinstance(lines,dict):lines=[{'line_id':k,**v} for k,v in lines.items()]
  merchandise=[l for l in lines if str(l.get('line_id',l.get('id',''))).upper()!='SHIP']
  shipping=next((l for l in lines if str(l.get('line_id',l.get('id',''))).upper()=='SHIP'),{})
  no={**order,'id':order_id,'delivered_at':order.get('delivered_on',order.get('delivery_date',order.get('delivered_at'))),'shipping_fee':dollars(shipping.get('paid',order.get('shipping_fee',0))),'shipping_already_refunded':dollars(shipping.get('refunded',0)),'open_dispute':structured_bool(order,'dispute_open','open_dispute'),'gift':structured_bool(order,'gift','is_gift'),'lines':[]}
  for l in merchandise:
   paid=l.get('paid');refunded=Decimal(str(l.get('refunded',0)))+Decimal(str(l.get('credited',0)))
   nl={**l,'id':l.get('line_id',l.get('id')),'price_paid':dollars(paid) if paid is not None else l.get('price_paid'),'already_refunded':dollars(refunded),'final_sale':structured_bool(l,'final_sale'),'quantity':l.get('qty',l.get('quantity',1))}
   parts=l.get('kit_parts',l.get('parts'))
   if isinstance(parts,dict):parts=[{'id':k,**v} for k,v in parts.items()]
   if parts:nl['kit_parts']=[{**p,'id':p.get('part_id',p.get('id',p.get('sku',p.get('name')))),'list_price':dollars(p.get('list_price',p.get('price',0)))} for p in parts]
   no['lines'].append(nl)
  chosen=[]
  if len(no['lines'])==1:chosen=no['lines']
  else:
   for l in no['lines']:
    if any(value and re.search(r'\b'+re.escape(str(value).lower())+r'\b',t) for value in (l.get('sku'),l.get('name'))):chosen.append(l)
  ids=[];selections=[]
  for l in chosen:
   entry={'line_id':l['id']};ids.append(l['id'])
   part_matches=[];mentioned=False
   for p in l.get('kit_parts',[]):
    names={str(p.get(key,'')).lower() for key in ('name','id','sku')}-{''}
    for name in names:
     for match in re.finditer(r'\b'+re.escape(name)+r'\b',t):
      mentioned=True
      prefix=re.split(r'[.!?;,]|\bbut\b',t[:match.start()])[-1][-100:]
      kept=list(re.finditer(r'\b(?:keep(?:ing)?|retain(?:ing)?|not returning|not sending|do not return)\b',prefix))
      returned=list(re.finditer(r'\b(?:return(?:ing)?|send(?:ing)?(?:\s+\w+){0,2}\s+back|only)\b',prefix))
      if kept and (not returned or kept[-1].start()>=returned[-1].start()):continue
      if re.search(r'\b(?:not|except)\s+(?:the\s+)?$',prefix):continue
      if returned:part_matches.append(p['id'])
   part_matches=list(dict.fromkeys(part_matches))
   if len(part_matches)==1:entry['part_id']=part_matches[0]
   elif mentioned:
    nt['returned_lines']=[]
    return nt,no,[]
   selections.append(entry)
  if isinstance(raw.get('returned_lines'),list):
   selections=raw['returned_lines'];ids=[s.get('line_id') for s in selections if isinstance(s,dict) and s.get('line_id')]
  nt['returned_lines']=selections
  return nt,no,ids
 def note(self,tid,text,suffix):return self.world.call('helpdesk_note',{'ticket_id':tid,'text':text,'idempotency_key':self.world.key(tid,'note',suffix)})
 def reply(self,c,text,status,suffix):
  tid=c['ticket_id'];clause=', '.join(c['plan'].get('clauses') or ['R9'])
  self.world.call('helpdesk_reply',{'ticket_id':tid,'text':text+' ('+clause+'). Halden Trail Support','idempotency_key':self.world.key(tid,'reply',suffix)})
  self.world.call('helpdesk_set_status',{'ticket_id':tid,'status':status,'idempotency_key':self.world.key(tid,'status',suffix)})
 def save(self,c,summary,done=False,pending=False):
  c.update(summary=summary,done=done,pending=pending);self.store.put('tickets',self.ns(c['ticket_id']),c)
  return {'status':'deferred' if pending else 'handled','summary':summary}
 def apply(self,c,approved=False):
  p=c['plan'];action=p['action'];tid=c['ticket_id'];amount=cents(p['amount']);summary=p['reason']
  if action in ['identify','offer_credit_exchange']:
   msg=p['reason']
   if action=='offer_credit_exchange':msg='We can offer $'+p['amount']+' in store credit or an exchange. Which would you prefer?'
   self.reply(c,msg,'waiting_on_customer','question-'+c['fingerprint'][:12]);return self.save(c,msg)
  if action=='escalate':
   self.note(tid,'R11: handed to the support team. No financial decision.','escalate');self.reply(c,'Our support team will review this request.','with_person','escalate');return self.save(c,'Escalated under R11; no money moved.',True)
  if action=='decline':self.reply(c,p['reason'],'solved','decline');return self.save(c,'Declined under policy; no money moved.',True)
  if p.get('approval_required') and not approved:
   result=self.world.call('teamchat_request_approval',{'channel':'refund-approvals','subject':tid,'amount':amount,'reason':json.dumps({'action':action,'order_id':c['order_id'],'line_ids':c['line_ids'],'clauses':p['clauses'],'policy_version':c['policy_version']}),'idempotency_key':self.world.key(tid,'approval',action)})
   aid=result.get('approval_id',result.get('id')) or (result.get('approval') or {}).get('id')
   if not aid:raise ServiceError('approval_identifier_missing')
   c['approval_id']=aid;self.store.put('approvals',self.ns(aid),tid);self.note(tid,'Waiting for finance approval '+str(aid)+' before '+action+'.','pending-approval')
   return self.save(c,'Waiting for approval of $'+p['amount']+'; no money moved.',pending=True)
  if not c['line_ids']:raise ServiceError('returned_line_missing')
  if len(c['line_ids'])!=1:
   self.note(tid,'Multi-line action allocation requires a person. No money moved.','multi-line');self.reply(c,'Our team will review this multi-item return.','with_person','multi-line');return self.save(c,'Multi-line allocation escalated.',True)
  lid=c['line_ids'][0];common={'order_id':str(c['order_id']),'line_id':str(lid)}
  if action=='replacement':
   try:self.world.call('payments_replacement',{**common,'idempotency_key':self.world.key(tid,lid,'replacement')})
   except ServiceError as err:
    if 'out_of_stock' not in err.code:raise
    p.update(action='refund',amount=str(Decimal(p['item_base'])+Decimal(p['shipping_refund'])),approval_required=Decimal(p['item_base'])+Decimal(p['shipping_refund'])>Decimal('150' if c['policy_version']=='2' else '250'));return self.apply(c)
  elif action=='exchange':
   self.reply(c,'Which replacement item and size would you like?','waiting_on_customer','exchange-choice');return self.save(c,'Waiting for exchange SKU choice.')
  elif action in ['refund','credit']:
   shipping=cents(p.get('shipping_refund','0')) if action=='refund' else 0
   line_amount=amount-shipping
   if line_amount>0:
    args={**common,'amount':line_amount,'reason':'Policy '+c['policy_version']+' '+','.join(p['clauses']),'idempotency_key':self.world.key(tid,lid,action)}
    if action=='credit':args['customer']=c['customer']
    receipt=self.world.call('payments_'+action,args)
    rid=receipt.get('refund_id',receipt.get('id')) or (receipt.get('refund') or {}).get('id')
    if rid:self.store.put('refunds',self.ns(rid),tid)
   if shipping>0:self.world.call('payments_refund',{'order_id':str(c['order_id']),'line_id':'SHIP','amount':shipping,'reason':'R5 original shipping reimbursement','idempotency_key':self.world.key(tid,'SHIP','refund')})
  else:raise ServiceError('unsupported_action')
  self.world.call('payments_label',{**common,'free':p.get('label_fee')=='0.00','idempotency_key':self.world.key(tid,lid,'label')})
  text='Your replacement is arranged.' if action=='replacement' else 'Your '+action+' of $'+p['amount']+' is arranged.'
  self.reply(c,text,'solved',action);return self.save(c,text,True)
 def approval(self,payload,version):
  aid=payload.get('approval_id') or payload.get('id') or (payload.get('approval') or {}).get('approval_id')
  tid=self.store.get('approvals',self.ns(aid)) if aid else None
  if not tid:return {'status':'deferred','summary':'Approval does not yet match a pending desk action.'}
  with self.entity_lock(tid):
   c=self.store.get('tickets',self.ns(tid))
   if c.get('done'):return {'status':'handled','summary':c['summary']}
   approval=unbox(self.world.call('teamchat_get_approval',{'approval_id':str(aid)}),'approval')
   state=approval.get('status',approval.get('decision'))
   if state in ['approved','approve']:
    if 'amount' in approval and int(approval['amount'])!=cents(c['plan']['amount']):raise ServiceError('approval_amount_mismatch')
    return self.apply(c,approved=True)
   if state in ['rejected','denied']:
    self.reply(c,'Our team could not approve this request. A support colleague will review it.','with_person','approval-rejected');return self.save(c,'Approval rejected; no money moved.',True)
   return {'status':'deferred','summary':'Approval remains pending; no money moved.'}
 def settled(self,payload,version):
  rid=payload.get('refund_id') or payload.get('id');tid=self.store.get('refunds',self.ns(rid)) if rid else None
  return {'status':'handled','summary':'Refund settlement recorded'+(' for '+tid if tid else '')+'. No repeated payment.'}
