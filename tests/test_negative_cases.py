import pytest
from src.ui.mock_backend import load,mock_handle_turn
from src.ui.app import normalize_response,validate_question,submit_turn,new_session,LIVE,REFUSAL


@pytest.mark.parametrize('case',load('negative_cases'),ids=lambda c:c['test_id'])
def test_negative(case):
    e=case['expected']
    if e['outcome']=='input_validation':
        with pytest.raises(ValueError): validate_question(case['input'])
        return
    r=normalize_response(mock_handle_turn('negative',case['input']))
    if e['grounded'] is not None: assert r['grounded']==e['grounded']
    assert set(e['required_section_ids']) <= {c['section_id'] for c in r['citations']}
    if not r['grounded']: assert not r['citations']
    if e['outcome']=='clarification': assert not r['grounded']


class FaultBackend:
    def __init__(self,fault): self.fault=fault
    def handle_turn(self,session_id,query):
        if isinstance(self.fault,Exception): raise self.fault
        return self.fault


@pytest.mark.parametrize('case',load('mock_errors'),ids=lambda c:c['test_id'])
def test_injected_error(case):
    kind=case['inject']
    session=new_session(LIVE,1)
    if kind=='retriever_empty':
        # Actual orchestrator, injected empty retrieval; no vector or LLM call.
        from src.core.orchestrator import PolicyAssistant
        calls=[]
        def empty(query):
            calls.append(query)
            return []
        message=submit_turn(session,case['input'],PolicyAssistant(retriever_fn=empty))
        assert calls and not message.get('error')
        r=message['response']
        assert r['answer']==REFUSAL and not r['grounded'] and not r['citations'] and not r['retrieved_chunks']
    else:
        fault={'TimeoutError':TimeoutError('private timeout detail'), 'RuntimeError':RuntimeError('private runtime detail')}.get(kind,case.get('payload'))
        message=submit_turn(session,case.get('input','How many annual leave days do I get?'),FaultBackend(fault))
        assert message.get('error') and 'response' not in message
        assert 'try again' in message['content'].lower()
        assert 'private' not in message['content'] and 'Traceback' not in message['content']
        if kind=='TimeoutError': assert 'timed out' in message['content']
        # Recovery through a valid injected response (not actual RAG).
        good=mock_handle_turn('recovery','How many annual leave days do full-time employees get?')
        recovered=submit_turn(session,'How many annual leave days do full-time employees get?',FaultBackend(good))
        assert not recovered.get('error') and recovered['response']['grounded']
        assert sum('response' in m for m in session['messages'])==1
