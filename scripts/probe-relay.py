import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.mcp_client import MCP
config=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
client=MCP(config['connect']['mcp_url'],config['relay_key'])
info=client.initialize();tools=client.list_tools()
out=Path(__file__).resolve().parents[1]/'docs/relay-tool-schemas.json'
out.write_text(json.dumps({'server':info,'tools':tools},indent=2)+'\n',encoding='utf-8')
print(json.dumps({'connected':True,'schema_file':str(out),'tool_names':[t['name'] for t in tools['tools']]}))
