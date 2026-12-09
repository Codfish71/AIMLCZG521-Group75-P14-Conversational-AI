import pytest
from src.ui.app import validate_question, normalize_response, new_session, MOCK, LIVE, export_transcript
from src.ui.mock_backend import mock_handle_turn

def test_input():
    for q in ('','   ', 'x'*2001):
        with pytest.raises(ValueError): validate_question(q)

def test_response():
    r=normalize_response(mock_handle_turn('ui','How many annual leave days do full-time employees get?'))
    assert r['citations'][0]['section_id']=='LV-01'
    assert r['retrieved_chunks']

def test_sessions():
    a,b=new_session(MOCK,1),new_session(LIVE,2)
    assert a['id']!=b['id'] and not a['messages'] and not b['messages']
    assert '"mock_evidence_only": true' in export_transcript(a)

def test_invalid_response():
    with pytest.raises(ValueError): normalize_response({'answer':None})

def test_streamlit_startup():
    pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    a=AppTest.from_file('src/ui/app.py').run(timeout=30)
    assert not a.exception
    assert a.radio[0].value==MOCK
