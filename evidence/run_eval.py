"""Execute real calls; structural checks are not semantic answer correctness."""
import argparse,json,csv,time,subprocess,os,sys,re
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from src.ui.mock_backend import load,mock_handle_turn
from src.ui.app import validate_question,normalize_response

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['mock','extractive','gemini'],required=True);p.add_argument('--limit',type=int);a=p.parse_args()
    backend=None
    if a.mode!='mock':
        from dotenv import load_dotenv
        load_dotenv(ROOT/'.env')
        if a.mode=='extractive': os.environ['GEMINI_API_KEY']=''
        elif not os.getenv('GEMINI_API_KEY','').strip(): p.error('Gemini key required')
        from main import create_app
        backend=create_app()
    cases=load('evaluation_dataset')['cases']; cases=cases[:a.limit] if a.limit else cases
    rows=[]; run=uuid4().hex
    for case in cases:
        cid=case['test_id']; histories={}; ids={}; turns=[]
        seq=case.get('turns',case.get('steps',[case]))
        if cid.startswith(('E','U')):
            rows.append({'test_id':cid,'status':'NOT_RUN','reason':'Requires explicit failure injection or browser/UI test','turns':[]});continue
        for t in seq:
            alias=t.get('session_id','default')
            if t.get('action')=='reset':
                histories.pop(alias,None);ids.pop(alias,None);continue
            history=histories.setdefault(alias,[]); sid=ids.setdefault(alias,uuid4().hex)
            q=t['input']; e=t['expected']; start=time.perf_counter(); actual=None; reason=''; status='FAIL'
            try:
                clean=validate_question(q)
            except ValueError as exc:
                reason=str(exc);status='PASS' if e['outcome']=='input_validation' else 'FAIL'
            else:
                try:
                    raw=mock_handle_turn(sid,clean,history) if backend is None else backend.handle_turn(sid,clean)
                    actual=normalize_response(raw)
                    history.extend([{'role':'user','content':clean},{'role':'assistant','content':actual['answer']}])
                    required={(c['doc_name'],c['section_id']) for c in e['required_citations']}
                    returned={(c['doc_name'],c['section_id']) for c in actual['citations']}
                    used=set(re.findall(r'\[([^\[\]#]+)#([A-Z]{2}-\d{2})\]',actual['answer']))
                    checks=(e['outcome']!='input_validation' and (e['grounded'] is None or actual['grounded']==e['grounded']) and required<=returned and (actual['grounded'] or not returned))
                    status='REVIEW' if checks else 'FAIL'
                    reason='Structural checks passed; manually review answer, context and citation relevance.' if checks else 'Structural checks failed.'
                    actual['inline_citations']=sorted(used)
                except Exception as exc: reason=type(exc).__name__;status='ERROR'
            turns.append({'input':q,'session_id':sid,'expected':e,'actual':actual,'status':status,'reason':reason,'latency_ms':round((time.perf_counter()-start)*1000,2)})
        statuses={t['status'] for t in turns};status=next((x for x in ['ERROR','FAIL','REVIEW','PASS'] if x in statuses),'NOT_RUN')
        rows.append({'test_id':cid,'status':status,'turns':turns})
    out=ROOT/'evidence/results'/run;out.mkdir(parents=True)
    commit=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,cwd=ROOT).stdout.strip()
    report={'mode':a.mode,'mock_evidence_only':a.mode=='mock','git_commit':commit,'utc':datetime.now(timezone.utc).isoformat(),'results':rows}
    (out/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    with (out/'summary.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['test_id','status']);w.writerows((r['test_id'],r['status']) for r in rows)
    print(out);print({s:sum(r['status']==s for r in rows) for s in ['PASS','REVIEW','FAIL','ERROR','NOT_RUN']})
if __name__=='__main__': main()
