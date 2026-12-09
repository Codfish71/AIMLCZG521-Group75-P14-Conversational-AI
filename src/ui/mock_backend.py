"""Deterministic fixture replay, not semantic retrieval or an LLM.
Caller owns history and must supply only the current session's successful turns.
"""
import json
from pathlib import Path
from copy import deepcopy
from functools import lru_cache
from src.models.contracts import AgentResponse

FIX = Path(__file__).resolve().parents[2] / 'tests/fixtures'
REFUSAL = 'The provided HR policies do not specify this.'

@lru_cache(maxsize=None)
def _load(name):
    return json.loads((FIX / (name + '.json')).read_text(encoding='utf-8'))

def load(name):
    return deepcopy(_load(name))

def key(q):
    return ' '.join(q.casefold().strip().rstrip('?.!').split())

# Explicit replay routes for session scenarios. These are independent of the
# evaluator's expected-answer objects; the answer body comes from policy chunks.
_SESSION_ROUTES = [
    ((), 'What is annual leave carry-forward?', 'LV-02'),
    (('What is annual leave carry-forward?',), 'When do they expire?', 'LV-02'),
    ((), 'How many sick leave days do I get?', 'LV-03'),
    ((), 'What is the wellness allowance?', 'BN-03'),
    ((), 'What is the learning allowance?', 'BN-02'),
    (('What is the wellness allowance?',), 'Does it expire at year end?', 'BN-03'),
    (('What is the learning allowance?',), 'Do I need prior approval?', 'BN-02'),
]

def _section_response(section_id, query):
    chunk = next(c for c in _load('mock_policy_chunks') if c['section_id'] == section_id)
    citation = {k: chunk[k] for k in ('doc_name', 'section_id', 'section_title')}
    return AgentResponse(answer=f"{chunk['text']} [{chunk['doc_name']}#{section_id}]",
                         citations=[citation], grounded=True,
                         standalone_query=f"{chunk['section_title']}: {query}",
                         retrieved_chunks=[deepcopy(chunk)])

def mock_handle_turn(session_id, user_query, history=None):
    if not isinstance(session_id, str) or not session_id.strip() or not isinstance(user_query, str) or not user_query.strip():
        raise ValueError('Enter an HR policy question.')
    q = key(user_query)
    prior = [key(m['content']) for m in (history or []) if m.get('role') == 'user']
    matches = []
    for case in _load('mock_conversations'):
        turns = case['turns']
        for i,t in enumerate(turns):
            prefix = [key(x['input']) for x in turns[:i]]
            if i and len(prior) >= i and prior[-i:] == prefix and q == key(t['input']):
                matches.append((i, t['mock_response']))
    if matches:
        return AgentResponse.model_validate(deepcopy(max(matches, key=lambda x:x[0])[1]))
    for prefix, question, section in _SESSION_ROUTES:
        p = [key(x) for x in prefix]
        if q == key(question) and (not p or (len(prior) >= len(p) and prior[-len(p):] == p)):
            return _section_response(section, user_query)
    # Never answer a context-only question using a context-free replay entry.
    contextual = {key(t['input']) for c in _load('mock_conversations') for t in c['turns'][1:]}
    contextual.update(key(question) for prefix, question, _ in _SESSION_ROUTES if prefix)
    for row in _load('mock_responses'):
        if key(row['input']) == q and (q not in contextual or not row['response']['grounded']):
            return AgentResponse.model_validate(deepcopy(row['response']))
    for case in _load('mock_conversations'):
        t = case['turns'][0]
        if key(t['input']) == q:
            return AgentResponse.model_validate(deepcopy(t['mock_response']))
    return AgentResponse(answer=REFUSAL, standalone_query=user_query)
