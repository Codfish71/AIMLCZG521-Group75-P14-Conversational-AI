import pytest
from src.ui.mock_backend import load, mock_handle_turn

def check(response, expected):
    assert response.answer.strip()
    if expected['grounded'] is not None: assert response.grounded == expected['grounded']
    required={(x['doc_name'],x['section_id']) for x in expected['required_citations']}
    assert required <= {(x.doc_name,x.section_id) for x in response.citations}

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
