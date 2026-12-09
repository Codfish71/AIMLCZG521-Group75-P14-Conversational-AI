import pytest
from src.ui.mock_backend import load, mock_handle_turn
from src.ui.app import normalize_response, new_session, submit_turn, MOCK, REFUSAL


def check(response, expected):
    actual = normalize_response(response)
    if expected['grounded'] is not None:
        assert actual['grounded'] == expected['grounded']
    required = {(c['doc_name'], c['section_id']) for c in expected['required_citations']}
    assert required <= {(c['doc_name'], c['section_id']) for c in actual['citations']}
    if expected['outcome'] == 'clarification':
        assert not actual['grounded'] and not actual['citations']
    assert actual['answer'].strip()


@pytest.mark.parametrize('case',load('positive_cases'),ids=lambda c:c['test_id'])
def test_positive(case):
    check(mock_handle_turn('test',case['input']),case['expected'])


@pytest.mark.parametrize('case',load('mock_conversations'),ids=lambda c:c['test_id'])
def test_conversation(case):
    history=[]
    for t in case['turns']:
        r=mock_handle_turn(case['session_id'],t['input'],history)
        check(r,t['expected'])
        history.extend([{'role':'user','content':t['input']},{'role':'assistant','content':r.answer}])


def test_isolation():
    h=[{'role':'user','content':'How many annual leave days do I get?'}]
    assert mock_handle_turn('a','Can I carry them forward?',h).grounded
    assert not mock_handle_turn('b','Can I carry them forward?',[]).grounded


@pytest.mark.parametrize('case',load('session_cases'),ids=lambda c:c['test_id'])
def test_session_case(case):
    sessions={}
    for step in case['steps']:
        alias=step['session_id']
        if step.get('action')=='reset':
            old=sessions.pop(alias)
            fresh=new_session(MOCK, len(sessions)+1)
            assert fresh['id'] != old['id'] and not fresh['messages']
            sessions['NEW']=fresh
            continue
        session=sessions.setdefault(alias,new_session(MOCK,len(sessions)+1))
        assert len({s['id'] for s in sessions.values()}) == len(sessions)
        message=submit_turn(session,step['input'])
        assert not message.get('error'), message
        check(message['response'],step['expected'])
