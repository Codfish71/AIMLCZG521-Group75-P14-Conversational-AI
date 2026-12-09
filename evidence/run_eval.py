"""Backend evaluation plus optional separately executed fault/UI regressions.
REVIEW is not PASS: structural checks cannot establish semantic correctness.
Run from repository root. No expected answers are changed or used by live backend.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.ui.mock_backend import load,mock_handle_turn
from src.ui.app import validate_question,normalize_response,new_session,MOCK,LIVE,REFUSAL,INLINE


def pairs(items):
    return {(c['doc_name'],c['section_id']) for c in items}


def assess(actual,expected,mode):
    required=pairs(expected['required_citations'])
    returned=pairs(actual['citations']); retrieved=pairs(actual['retrieved_chunks'])
    used=set(INLINE.findall(actual['answer']))
    checks={
        'nonempty_answer':bool(actual['answer'].strip()),
        'grounding_matches':expected['grounded'] is None or actual['grounded']==expected['grounded'],
        'expected_retrieved':required<=retrieved,
        'expected_structured_citations':required<=returned,
        'inline_citations_supported':used<=returned,
        'grounding_consistent':actual['grounded']==bool(returned),
    }
    if mode!='mock':
        checks['expected_inline_citations']=required<=used
        checks['grounded_has_inline_citation']=not actual['grounded'] or bool(used)
    if expected['outcome']=='clarification':
        checks['no_grounding_for_ambiguous_question']=not actual['grounded'] and not returned
    if expected['outcome']=='no_evidence':
        checks['safe_fallback']=actual['answer'].strip()==REFUSAL and not actual['grounded'] and not returned
    if expected['outcome']=='input_validation':
        checks['input_rejected']=False
    ranks=[(c['doc_name'],c['section_id']) for c in actual['retrieved_chunks']]
    metrics={'required_citations':sorted(required),'retrieved_citations':ranks,
             'structured_citations':sorted(returned),'inline_citations':sorted(used),
             'missing_retrieved':sorted(required-retrieved),'missing_structured':sorted(required-returned),
             'missing_inline':sorted(required-used) if mode!='mock' else None,
             'retrieval_coverage':len(required&retrieved)/len(required) if required else None,
             'hit_at_1':bool(ranks and ranks[0] in required) if required else None,
             'hit_at_k':bool(required&retrieved) if required else None,
             'semantic_correctness':'NOT_ASSESSED'}
    failed=[name for name,ok in checks.items() if not ok]
    return ('FAIL' if failed else 'REVIEW', 'Failed: '+', '.join(failed) if failed else 'Structural checks passed; semantic correctness and context require review.',checks,metrics)


def run_regressions(out):
    """Actually execute E/U tests; no test result is inferred from fixture names."""
    xml=out/'fault_ui_pytest.xml'
    cmd=[sys.executable,'-m','pytest','tests/test_negative_cases.py','tests/test_ui.py',
         '-k','test_injected_error or test_ui_case','-v',f'--junitxml={xml}']
    result=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    (out/'fault_ui_pytest.txt').write_text(result.stdout,encoding='utf-8')
    found={}
    if xml.exists():
        for t in ET.parse(xml).iter('testcase'):
            name=t.get('name','')
            for cid in [f'E{i:03}' for i in range(1,7)]+[f'U{i:03}' for i in range(1,9)]:
                if name.endswith(f'[{cid}]'):
                    detail=next((t.find(x) for x in ('error','failure','skipped') if t.find(x) is not None),None)
                    status={'error':'ERROR','failure':'FAIL','skipped':'NOT_RUN'}.get(detail.tag,'ERROR') if detail is not None else 'PASS'
                    reason=(detail.get('message','') if detail is not None else 'Executed pytest assertions passed.')
                    found[cid]={'status':status,'reason':reason,'pytest_case':name,'duration_s':float(t.get('time','0')),
                                'evidence_file':xml.name,'execution_kind':'injected fault' if cid.startswith('E') else 'Streamlit AppTest with controlled backend'}
    return found,result.returncode


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['mock','extractive','gemini'],required=True)
    p.add_argument('--limit',type=int)
    p.add_argument('--include-regressions',action='store_true',help='Run separate injected-error and Streamlit tests in this run')
    a=p.parse_args()
    if a.limit is not None and a.limit<1: p.error('--limit must be positive')
    backend=None
    if a.mode!='mock':
        from dotenv import load_dotenv
        load_dotenv(ROOT/'.env')
        if a.mode=='extractive': os.environ['GEMINI_API_KEY']=''
        elif not os.getenv('GEMINI_API_KEY','').strip(): p.error('Gemini key required')
        from main import create_app
        backend=create_app()
    cases=load('evaluation_dataset')['cases']
    if a.limit is not None: cases=cases[:a.limit]
    out=ROOT/'evidence/results'/uuid4().hex; out.mkdir(parents=True)
    regressions,pytest_exit=run_regressions(out) if a.include_regressions else ({},None)
    rows=[]
    for case in cases:
        cid=case['test_id']; sessions={}; turns=[]; reset_events=[]
        if cid.startswith(('E','U')):
            result=regressions.get(cid,{'status':'NOT_RUN','reason':('No matching pytest result; inspect fault_ui_pytest.txt.' if a.include_regressions else 'Intentionally excluded from backend loop; use --include-regressions to execute separately.')})
            rows.append({'test_id':cid,'turns':[],**result});continue
        for t in case.get('turns',case.get('steps',[case])):
            alias=t.get('session_id','default')
            if t.get('action')=='reset':
                old=sessions.pop(alias,None); fresh=new_session(MOCK if a.mode=='mock' else LIVE,len(sessions)+1)
                sessions['NEW']=fresh
                ok=old is not None and old['id']!=fresh['id'] and not fresh['messages']
                reset_events.append({'old_session_id':old['id'] if old else None,'new_session_id':fresh['id'],'empty_history':not fresh['messages'],'status':'PASS' if ok else 'FAIL','scope':'runner session rotation; actual UI reset is U006'})
                continue
            session=sessions.setdefault(alias,new_session(MOCK if a.mode=='mock' else LIVE,len(sessions)+1)); sid=session['id'];history=session['messages']
            q=t['input']; e=t['expected']; started=time.perf_counter(); actual=None; raw=None; checks={};metrics={}
            try:
                clean=validate_question(q)
            except ValueError as exc:
                status='PASS' if e['outcome']=='input_validation' else 'FAIL'; reason=str(exc);checks={'input_rejected_as_expected':status=='PASS'}
            else:
                try:
                    response=mock_handle_turn(sid,clean,history) if backend is None else backend.handle_turn(sid,clean)
                    raw=response.model_dump(mode='json') if hasattr(response,'model_dump') else response
                    actual=normalize_response(response)
                    history.extend([{'role':'user','content':clean},{'role':'assistant','content':actual['answer']}])
                    status,reason,checks,metrics=assess(actual,e,a.mode)
                except (ValueError,TypeError) as exc:
                    status='FAIL' if raw is not None else 'ERROR';reason=f'{type(exc).__name__}: {exc}'
                except Exception as exc:
                    status='ERROR';reason=type(exc).__name__
            turns.append({'input':q,'session_id':sid,'expected':e,'actual':actual,'raw_invalid_response':raw if actual is None else None,
                          'checks':checks,'metrics':metrics,'status':status,'reason':reason,'latency_ms':round((time.perf_counter()-started)*1000,2)})
        statuses={t['status'] for t in turns+reset_events}
        status=next((x for x in ['ERROR','FAIL','REVIEW','PASS'] if x in statuses),'NOT_RUN')
        rows.append({'test_id':cid,'status':status,'execution_kind':'fixture replay' if a.mode=='mock' else 'actual backend','turns':turns,'reset_events':reset_events})
    counts={s:sum(r['status']==s for r in rows) for s in ['PASS','REVIEW','FAIL','ERROR','NOT_RUN']}
    commit=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,cwd=ROOT).stdout.strip()
    git_status=subprocess.run(['git','status','--porcelain','--untracked-files=no'],capture_output=True,text=True,cwd=ROOT).stdout.strip()
    report={'mode':a.mode,'mock_evidence_only':a.mode=='mock','git_commit':commit,'tracked_worktree_dirty':bool(git_status),
            'utc':datetime.now(timezone.utc).isoformat(),'counts':counts,'regression_pytest_exit':pytest_exit,
            'notes':['REVIEW is not semantic correctness.','Injected fault/UI test PASS is not RAG accuracy.','Mock results are simulated.'], 'results':rows}
    (out/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    with (out/'summary.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['test_id','status','execution_kind','reason']);w.writerows((r['test_id'],r['status'],r.get('execution_kind',''),r.get('reason','; '.join(t['reason'] for t in r['turns'] if t['status'] in ('FAIL','ERROR')))) for r in rows)
    lines=[f'# Evaluation — {a.mode}',f'Commit: {commit or "unavailable"}; tracked worktree dirty: {bool(git_status)}','', '| Status | Count |','|---|---:|']+[f'| {k} | {v} |' for k,v in counts.items()]+['','REVIEW is not semantic correctness. Injected fault and UI tests are separate from RAG accuracy.','', '| Case | Status | Reason |','|---|---|---|']
    for r in rows:
        if r['status'] in ('FAIL','ERROR','NOT_RUN'):
            reason=r.get('reason','; '.join(t['reason'] for t in r['turns'] if t['status'] in ('FAIL','ERROR')))
            lines.append(f"| {r['test_id']} | {r['status']} | {reason.replace('|','/').replace(chr(10),' ')} |")
    (out/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(out);print(counts)
    return 1 if counts['FAIL'] or counts['ERROR'] or (pytest_exit not in (None,0)) else 0

if __name__=='__main__': sys.exit(main())
