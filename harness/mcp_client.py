"""Small synchronous Streamable HTTP JSON-RPC client. Never logs bearer values."""
import json
import requests

class MCP:
    def __init__(self,url,token,timeout=40):
        self.url=url;self.timeout=timeout;self.session=requests.Session();self.counter=0
        self.session.headers.update({'Authorization':'Bearer '+token,'Accept':'application/json, text/event-stream','Content-Type':'application/json'})
    def rpc(self,method,params=None,notification=False):
        self.counter+=1
        body={'jsonrpc':'2.0','method':method,'params':params or {}}
        if not notification:body['id']=self.counter
        r=self.session.post(self.url,json=body,timeout=self.timeout)
        r.raise_for_status()
        if r.headers.get('mcp-session-id'):self.session.headers['Mcp-Session-Id']=r.headers['mcp-session-id']
        if notification or r.status_code==202 or not r.content:return None
        if 'event-stream' in r.headers.get('Content-Type',''):
            messages=[json.loads(line[5:].strip()) for line in r.text.splitlines() if line.startswith('data:')]
            response=next((x for x in messages if x.get('id')==body.get('id')),None)
            if response is None:raise RuntimeError('MCP response ID missing')
        else:response=r.json()
        if response.get('error'):raise RuntimeError(json.dumps(response['error']))
        return response.get('result')
    def initialize(self):
        result=self.rpc('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'hiwot-week2-harness','version':'0.1.0'}})
        self.rpc('notifications/initialized',notification=True)
        return result
    def list_tools(self):return self.rpc('tools/list')
    def call(self,name,arguments):return self.rpc('tools/call',{'name':name,'arguments':arguments})

def unwrap(result):
    if isinstance(result,dict) and result.get('isError'):raise RuntimeError(json.dumps(result))
    if isinstance(result,dict) and result.get('structuredContent') is not None:return result['structuredContent']
    if isinstance(result,dict):
        blocks=[x['text'] for x in result.get('content',[]) if x.get('type')=='text']
        if len(blocks)==1:
            try:return json.loads(blocks[0])
            except ValueError:return {'text':blocks[0]}
    return result
