"""Fixture replay only; no semantic retrieval or LLM. History belongs to caller."""
import json
from pathlib import Path
from copy import deepcopy
from src.models.contracts import AgentResponse

FIX = Path(__file__).resolve().parents[2] / 'tests/fixtures'
def load(name):
    return json.loads((FIX / (name + '.json')).read_text(encoding='utf-8'))

def key(q):
    return ' '.join(q.casefold().strip().rstrip('?.!').split())

def mock_handle_turn(session_id, user_query, history=None):
    if not session_id or not isinstance(user_query,str) or not user_query.strip():
        raise ValueError('Enter an HR policy question.')
    q=key(user_query)
    prior=[key(m['content']) for m in (history or []) if m.get('role')=='user']
    # Prefer the longest matching conversation prefix; never infer context across sessions.
    matches=[]
    for case in load('mock_conversations'):
        turns=case['turns']
        for i,t in enumerate(turns):
            prefix=[key(x['input']) for x in turns[:i]]
            if i and len(prior)>=i and prior[-i:]==prefix and q==key(t['input']):
                matches.append((i,t['mock_response']))
    if matches:
        return AgentResponse.model_validate(deepcopy(max(matches,key=lambda x:x[0])[1]))
    for row in load('mock_responses'):
        if key(row['input'])==q:
            return AgentResponse.model_validate(deepcopy(row['response']))
    for case in load('mock_conversations'):
        t=case['turns'][0]
        if key(t['input'])==q:
            return AgentResponse.model_validate(deepcopy(t['mock_response']))
    return AgentResponse(answer='The provided HR policies do not specify this.', standalone_query=user_query)
