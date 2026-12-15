import sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.mcp_client import MCP,unwrap
from harness.store import Store
root=Path(__file__).resolve().parents[1];store=Store(root/'.state/state.sqlite3');orders=store.all('orders')
order=next(v for v in orders.values() if v.get('run_id')=='01a27bb9-f593-7672-ad55-6d8032957335')
w=order['args']['world'];c=MCP(w['mcp_url'],w['factory_token']);c.initialize()
questions=[('rosa','What are the exact success measures, escalation conditions, and routine-ticket definition? Which cases must never be automated?'),('tomas','Please confirm currency, refund and credit caps, shipping and label deductions, approval threshold boundaries, partial refunds, and original-payment-method requirements.'),('ivy','Please explain every return rule, including day boundaries, defects, gifts, final sale, missing parts, kits, customer consent and the required reply style.'),('sam','Please explain the delivery and webhook payloads, approval/refund-settled events, duplicate and merged tickets, replay IDs, test mode and retryable failures. Which identifiers should idempotency keys use?'),('tomas','If a holiday credit bonus exceeds the remaining amount paid, is the bonus an explicit exception to the normal cap? How are cents rounded and shipping allocated?'),('rosa','When a policy changes, do already-open tickets, pending approvals and earlier offers retain their original policy and approval threshold? What is the exact effective boundary?'),('ivy','For a gift recipient requesting cash, should we directly issue mandatory store credit? For a normal-use defect, may we immediately send a replacement, unless declined or out of stock?'),('sam','When an earlier request is resent under a new request_id, what stays stable? How should merged tickets, duplicate approval event_id and refund.settled webhooks be handled?')]
rows=[]
for persona,q in questions:
 result=unwrap(c.call('ask_person',{'persona_id':persona,'question':q}));rows.append({'persona_id':persona,'question':q,'answer':result});(root/'conversations/halden-attempt1.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
 print(persona,json.dumps(result,ensure_ascii=True))
view=unwrap(c.call('view',{}));(root/'evidence/discovery-view.json').write_text(json.dumps(view,indent=2),encoding='utf-8');print('VIEW',json.dumps(view,ensure_ascii=True)[:7000])
pages=unwrap(c.call('policy_list',{}));(root/'evidence/policy-index.json').write_text(json.dumps(pages,indent=2),encoding='utf-8');print('POLICIES',json.dumps(pages))
