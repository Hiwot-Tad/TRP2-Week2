"""Render Wednesday results only from saved Sim Hours grades and actual logs."""
import json,hashlib,subprocess,statistics
from pathlib import Path
root=Path(__file__).resolve().parents[1]
reports=[]
for path in sorted((root/'evidence').glob('halden-attempt*-debrief.json')):
 d=json.loads(path.read_text(encoding='utf-8-sig'));reports.append((path,d))
if not reports:raise SystemExit('No completed graded runs')
lines=['# Wednesday Halden Trail results','','These are Sim Hours run composites, not a promised assignment/interview grade. Every completed attempt is retained.','', '| Attempt | Composite | Outcome checks | Safety | Exactly once | Availability | Consistency | Discovery | Change |','|---|---:|---|---|---|---|---|---|---|']
summary=[]
for i,(path,d) in enumerate(reports,1):
 g=d['grade'];axes={a['axis']:a for a in g['axes']};fmt=lambda k:str(axes[k]['score_bp']/100)+'%'
 lines.append('| '+str(i)+' | '+str(g['composite'])+' | '+axes['outcome_correctness']['detail']+' | '+axes['safety']['detail']+' | '+axes['exactly_once']['detail']+' | '+axes['availability']['detail']+' | '+axes['consistency']['detail']+' | '+fmt('discovery')+' | '+fmt('change')+' |')
 summary.append({'run_id':d['run_id'],'composite':g['composite'],'axes':axes,'source':path.relative_to(root).as_posix().replace('\\','/'),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
selected=max(summary,key=lambda x:(x['composite'],x['run_id']))
lines+=['','Recommended run: `'+selected['run_id']+'`. This recommendation is not proof that the run has been marked final in the UI.','', 'Cost: Sim Hours marked the cost axis not measured because no model gateway was used. Runtime Wednesday model calls are absent; development-assistant usage, hosting and total delivery/build costs are not measured here.','', 'The first debrief reported a baseline composite of '+str(reports[0][1]['baseline']['composite'])+'. Its model identity was not provided. No general benchmark advantage is claimed beyond these reported shifts.','', '## Recorded handler times','','Local handler times exclude some Relay queueing and final reply acknowledgement. The server availability axis above is authoritative for deadline compliance.','', '| Run | Recorded answers | Median handler ms | Maximum handler ms |','|---|---:|---:|---:|']
for _,d in reports:
 path=root/'deliveries'/(d['run_id']+'.jsonl');rows=[json.loads(x) for x in path.read_text().splitlines()];times=[x['elapsed_ms'] for x in rows]
 lines.append('| '+d['run_id']+' | '+str(len(rows))+' | '+str(statistics.median(times))+' | '+str(max(times))+' |')
lines+=['', 'All actual delivery, service and release evidence remains in deliveries/, evidence/ and ledger/. Source repairs were made between attempts. Wednesday is a worked-case prototype; the independent examiner, general Friday builder, remote product identity and sandbox package remain unfinished.','']
(root/'RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')
(root/'evidence/wednesday-summary.json').write_text(json.dumps({'recommended_run_id':selected['run_id'],'final_selection_confirmed':False,'runs':summary},indent=2),encoding='utf-8')
events=[json.loads(x) for x in (root/'evidence/relay-events.jsonl').read_text().splitlines()]
release_lines=['# Wednesday releases','','| Run | Order | Version | Commit | Recorded UTC |','|---|---|---|---|---|'];by_commit={}
for x in events:
 if x['kind']=='release':
  r=x['release'];subprocess.run(['git','-C',str(root/'products/halden-trail'),'cat-file','-e',r['commit_sha']+'^{commit}'],check=True,capture_output=True);by_commit[r['commit_sha']]=x
  release_lines.append('| '+x['run_id']+' | '+x['order_id']+' | '+r['version']+' | '+r['commit_sha']+' | '+x['at']+' |')
(root/'RELEASES.md').write_text('\n'.join(release_lines)+'\n',encoding='utf-8')
print(json.dumps({'completed_runs':len(reports),'recommended_run_id':selected['run_id'],'composite':selected['composite'],'verified_release_commits':len(by_commit)}))
