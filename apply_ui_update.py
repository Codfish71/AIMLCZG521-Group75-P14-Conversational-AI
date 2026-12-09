"""Run from repository root after merge. Preview changes with git diff."""
from pathlib import Path
import re,json,hashlib
root=Path(__file__).resolve().parent
app=root/'src/ui/app.py'; s=app.read_text(encoding='utf-8')
if 'from src.ui.mock_backend import mock_handle_turn' not in s:
    s,n=re.subn(r'# Entirely invented fixtures.*?\nSUGGESTIONS = ', 'from src.ui.mock_backend import mock_handle_turn\n\nSUGGESTIONS = ',s,flags=re.S)
    if n!=1: raise SystemExit('Unexpected app.py fixture block; no update applied.')
    s,n=re.subn(r'\ndef mock_handle_turn\(.*?\n\ndef as_dict', '\n\ndef as_dict',s,flags=re.S)
    if n!=1: raise SystemExit('Unexpected app.py mock function; no update applied.')
    s=s.replace('How many annual leave days do I get?', 'How many annual leave days do full-time employees get?').replace('Can I carry forward unused leave?', 'How many annual leave days can I carry forward and when do they expire?')
    s=s.replace('What medical insurance is available?', 'How much sick leave do I get?').replace('How do I submit a reimbursement?', 'How many annual leave days do I get?')
    s=s.replace('Mock uses invented examples.', 'Mock replays synthetic test fixtures.')
    app.write_text(s,encoding='utf-8')
req=root/'requirements.txt'; s=req.read_text(encoding='utf-8')
if not re.search(r'^streamlit\b',s,re.M|re.I): req.write_text(s.rstrip()+'\nstreamlit>=1.40,<2\n',encoding='utf-8')
# Corpus content check: compare section text, ignoring line-ending differences.
fix=root/'tests/fixtures'; chunks=json.loads((fix/'mock_policy_chunks.json').read_text(encoding='utf-8'))
actual={}
for p in (root/'data/hr_policies').glob('*.md'):
    bits=re.split(r'^##\s+([A-Z]{2}-\d{2})\s+[-—–]\s+(.+?)\s*$',p.read_text(encoding='utf-8'),flags=re.M)
    for i in range(1,len(bits),3): actual[bits[i]]=(p.name,bits[i+1], ' '.join(bits[i+2].split()))
issues=[c['section_id'] for c in chunks if actual.get(c['section_id'])!=(c['doc_name'],c['section_title'],' '.join(c['text'].split()))]
if issues or len(actual)!=len(chunks): raise SystemExit(f'Corpus mismatch: {issues}; actual sections={len(actual)}. Review before final evaluation.')
print('UI and requirements updated; corpus sections match:',len(actual))
