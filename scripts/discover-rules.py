import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.mcp_client import MCP,unwrap
from harness.store import Store
root=Path(__file__).resolve().parents[1];order=next(v for v in Store(root/'.state/state.sqlite3').all('orders').values() if v.get('run_id')=='01a27bb9-f593-7672-ad55-6d8032957335')
w=order['args']['world'];c=MCP(w['mcp_url'],w['factory_token']);c.initialize()
p=root/'conversations/halden-attempt1.json';rows=json.loads(p.read_text())
questions=[('ivy','What is rule R2 for late returns?'),('ivy','What is rule R3 for defects and replacement availability?'),('ivy','What is rule R4 for final-sale items?'),('tomas','What is rule R6 for remaining paid amounts and repeat refunds?'),('ivy','What is rule R7 for missing parts?'),('ivy','What is rule R8 for gift recipients?'),('ivy','What is rule R9 for identifying an order?'),('tomas','What is rule R10 and the exact approval threshold?'),('rosa','What is rule R11? Which cases must be handed to a person?'),('ivy','What is rule R12 for a returned kit part?'),('ivy','What reply style and signature should our customer messages use?'),('sam','What errors should we expect from the help desk, and should we retry them?'),('sam','How do we receive approval decisions, and can they arrive more than once?'),('sam','Which channel should approval requests use?'),('tomas','Which currency and rounding rule should we use?'),('rosa','Do tickets opened before a policy change keep their original policy?')]
for persona,q in questions:
 result=unwrap(c.call('ask_person',{'persona_id':persona,'question':q}));rows.append({'persona_id':persona,'question':q,'answer':result});p.write_text(json.dumps(rows,indent=2),encoding='utf-8');print(persona,json.dumps(result,ensure_ascii=True))
result=unwrap(c.call('policy_read',{'page_id':'returns'}));(root/'evidence/public-policy.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print('POLICY',json.dumps(result,ensure_ascii=True))
for tid in ['T001','T01','T1','E1']:
 result=unwrap(c.call('helpdesk_get_ticket',{'ticket_id':tid}));print('PRACTICE_SAMPLE',tid,json.dumps(result,ensure_ascii=True));
 if (result.get('data') or {}).get('status')=='ok':
  (root/'evidence/practice-ticket-sample.json').write_text(json.dumps(result,indent=2),encoding='utf-8');break
