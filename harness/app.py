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
   raw=unbox(self.world.call('helpdesk_get_ticket',{'ticket_id':tid}),'ticket')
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
   context={'ticket_id':tid,'order_id':order_id,'customer':customer,'line_ids':line_ids,'plan':result,'policy_version':pv,'fingerprint':sig,'raw_ticket':raw,'version':version,'done':False,'pending':False}
   self.store.put('tickets',self.ns(tid),context)
   self.note(tid,json.dumps({'policy_version':pv,'decision':result},ensure_ascii=True)[:1800],'decision-'+sig[:12])
   return self.apply(context)
 def normalize(self,raw,order,virtual_now,order_id):
  text=str(raw.get('text') or raw.get('body') or raw.get('message') or '');t=text.lower()
  nt={**raw,'message':text,'order_id':order_id,'created_at':local_date(virtual_now)}
  nt['requested_action']='credit' if re.search(r'\b(store credit|credit please|accept.{0,15}credit)\b',t) else 'exchange' if re.search(r'\b(exchange|swap)\b',t) else 'refund' if re.search(r'\b(refund|cash|money back|return)\b',t) else None
  nt['defective']=bool(re.search(r'\b(defect\w*|broken|crack\w*|leak\w*|faulty|damaged|stopped working|does not work|doesn.t work)\b',t))
  nt['normal_use']=bool(nt['defective'] and not re.search(r'\b(dropped|misused|ran over|accidentally broke)\b',t))
  nt['merchant_error']=nt['defective'] or bool(re.search(r'\b(wrong item|wrong product|sent me the wrong|damaged on arrival)\b',t))
  nt['unused']=True if re.search(r'\b(unused|unworn|unopened|tags? (?:still )?on|never (?:used|worn|opened)|new in (?:the )?box)\b',t) else False if re.search(r'\b(used it|worn it|heavily used)\b',t) else None
  nt['original_condition']=nt['unused']
  nt['missing_parts']=bool(re.search(r'\b(missing|without|lost)\b.{0,30}\b(part|lid|strap|piece|accessor|peg|pole|case|charger)',t))
  nt['replacement_declined']=bool(re.search(r'(?:decline|don.t want|do not want|no|not).{0,18}replacement',t))
  if not order:return nt,None,[]
  lines=order.get('lines',[])
  if isinstance(lines,dict):lines=[{'line_id':k,**v} for k,v in lines.items()]
  merchandise=[l for l in lines if str(l.get('line_id',l.get('id',''))).upper()!='SHIP']
  shipping=next((l for l in lines if str(l.get('line_id',l.get('id',''))).upper()=='SHIP'),{})
  no={**order,'id':order_id,'delivered_at':order.get('delivered_on',order.get('delivery_date',order.get('delivered_at'))),'shipping_fee':dollars(shipping.get('paid',order.get('shipping_fee',0))),'shipping_already_refunded':dollars(shipping.get('refunded',0)),'open_dispute':bool(order.get('dispute_open',order.get('open_dispute',False))),'gift':bool(order.get('gift',False)),'lines':[]}
  for l in merchandise:
   paid=l.get('paid',l.get('price_paid',0));refunded=l.get('refunded',0)+l.get('credited',0)
   nl={**l,'id':l.get('line_id',l.get('id')),'price_paid':dollars(paid),'already_refunded':dollars(refunded),'final_sale':bool(l.get('final_sale',False))}
   parts=l.get('kit_parts',l.get('parts'))
   if isinstance(parts,dict):parts=[{'id':k,**v} for k,v in parts.items()]
   if parts:nl['kit_parts']=[{**p,'id':p.get('part_id',p.get('id',p.get('sku',p.get('name')))),'list_price':dollars(p.get('list_price',p.get('price',0)))} for p in parts]
   no['lines'].append(nl)
  chosen=[]
  if len(no['lines'])==1:chosen=no['lines']
  else:
   for l in no['lines']:
    if (bool(l.get('sku')) and str(l['sku']).lower() in t) or (l.get('name') and str(l['name']).lower() in t):chosen.append(l)
  ids=[];selections=[]
  for l in chosen:
   entry={'line_id':l['id']};ids.append(l['id'])
   for p in l.get('kit_parts',[]):
    name=str(p.get('name',p.get('id',''))).lower()
    if name and re.search(r'\b'+re.escape(name)+r'\b',t) and re.search(r'\b(only|part|pan|pot)\b',t):entry['part_id']=p['id'];break
   selections.append(entry)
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
