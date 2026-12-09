import pytest
from pathlib import Path
from src.ui.app import validate_question,normalize_response,new_session,MOCK,LIVE,export_transcript,REFUSAL
from src.ui.mock_backend import mock_handle_turn,load

APP=Path(__file__).resolve().parents[1]/'src/ui/app.py'
QUESTION='How many annual leave days do I get?'


def test_input():
    for q in ('','   ','x'*2001):
        with pytest.raises(ValueError): validate_question(q)


def test_response():
    r=normalize_response(mock_handle_turn('ui','How many annual leave days do full-time employees get?'))
    assert r['citations'][0]['section_id']=='LV-01' and r['retrieved_chunks']


def test_sessions():
    a,b=new_session(MOCK,1),new_session(LIVE,2)
    assert a['id']!=b['id'] and not a['messages'] and not b['messages']
    assert '"mock_evidence_only": true' in export_transcript(a)


def test_invalid_response():
    with pytest.raises(ValueError): normalize_response({'answer':None})


def _app():
    pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    a=AppTest.from_file(str(APP),default_timeout=30).run()
    assert not a.exception and a.radio(key='hr_mode').value==MOCK
    return a


def _session(a,mode=MOCK):
    state=a.session_state
    return state['hr_sessions'][state[f'hr_selected_{mode}']]


def _ask(a,q):
    a.chat_input(key='hr_chat_input').set_value(q).run()
    assert not a.exception
    return a


class ControlledBackend:
    """Test double only; never used to report actual RAG performance."""
    def __init__(self,fail=False): self.fail=fail; self.calls=[]
    def handle_turn(self,sid,q):
        self.calls.append((sid,q))
        if self.fail:
            self.fail=False
            raise RuntimeError('private fault')
        return mock_handle_turn(sid,q)


def _switch_live(a,backend):
    a.session_state['hr_backend']=backend
    a.radio(key='hr_mode').set_value(LIVE).run()
    assert not a.exception
    return a


def test_streamlit_startup():
    _app()


@pytest.mark.parametrize('case',load('ui_cases'),ids=lambda c:c['test_id'])
def test_ui_case(case):
    a=_app(); cid=case['test_id']
    if cid=='U001':
        backend=ControlledBackend(); _switch_live(a,backend)
        _ask(a,'   ')
        assert not backend.calls and not _session(a,LIVE)['messages']
        assert any('Enter an HR policy question' in w.value for w in a.warning)
    elif cid=='U002':
        _ask(a,QUESTION); m=_session(a)['messages']
        assert [x['role'] for x in m]==['user','assistant']
        assert len(a.chat_message)==2
        assert any('LV-01' in c.value and 'Annual leave' in c.value for c in a.caption)
        assert any('annual_leave_policy.md' in x.value for x in a.markdown)
    elif cid=='U003':
        _ask(a,QUESTION); _ask(a,'Can I carry them forward?')
        m=_session(a)['messages']; assert [x['role'] for x in m]==['user','assistant','user','assistant']
        assert len(a.chat_message)==4 and m[-1]['response']['citations'][0]['section_id']=='LV-02'
    elif cid=='U004':
        _ask(a,QUESTION); a.toggle(key='hr_debug').set_value(True).run()
        assert not a.exception and any(x.label=='Technical execution details' for x in a.expander)
        assert a.json and any('Scores are simulated' in x.value for x in a.info)
        assert any('score:' in c.value for c in a.caption)
    elif cid=='U005':
        _ask(a,'Who won the cricket match?'); r=_session(a)['messages'][-1]['response']
        assert r['answer']==REFUSAL and not r['grounded'] and not r['citations']
        assert any('No policy citations returned' in c.value for c in a.caption)
    elif cid=='U006':
        _ask(a,QUESTION); old=_session(a)['id']; a.button(key='hr_reset').click().run()
        assert not a.exception and _session(a)['id']!=old and not _session(a)['messages'] and not a.chat_message
    elif cid=='U007':
        backend=ControlledBackend(fail=True); _switch_live(a,backend); _ask(a,QUESTION)
        m=_session(a,LIVE)['messages']; assert m[-1]['error'] and 'private fault' not in m[-1]['content']
        assert any('Request failed' in c.value for c in a.caption)
        a.button(key='hr_retry_turn').click().run()
        assert not a.exception and len(backend.calls)==2
        assert sum('response' in x for x in _session(a,LIVE)['messages'])==1
    elif cid=='U008':
        _ask(a,QUESTION); mock_id=_session(a)['id']; backend=ControlledBackend()
        _switch_live(a,backend); assert _session(a,LIVE)['id']!=mock_id
        _ask(a,QUESTION); assert len(backend.calls)==1 and backend.calls[0][0]==_session(a,LIVE)['id']
        assert any('INTEGRATED MODE' in x.value for x in a.info)
        a.radio(key='hr_mode').set_value(MOCK).run()
        assert not a.exception and _session(a)['id']==mock_id and len(_session(a)['messages'])==2
        assert any('DEVELOPMENT MODE' in x.value for x in a.warning)
    else: pytest.fail(f'Unimplemented UI scenario: {cid}')
