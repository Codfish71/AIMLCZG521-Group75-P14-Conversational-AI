"""P14 Employee HR Policy Guide — UI module, Group 75.
Run from repository root: python -m streamlit run src/ui/app.py
Mock mode is fixture replay only. Integrated mode calls main.create_app().
"""
from __future__ import annotations
import json
import logging
import re
import sys
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.ui.mock_backend import mock_handle_turn, load
from src.models.contracts import AgentResponse

MAX_QUESTION = 2000
MOCK = 'Mock · development'
LIVE = 'Integrated · group backend'
REFUSAL = 'The provided HR policies do not specify this.'
LOGGER = logging.getLogger(__name__)
INLINE = re.compile(r'\[([^\[\]#]+)#([A-Z]{2}-\d{2})\]')
SUGGESTIONS = ('How many annual leave days do full-time employees get?',
               'How many annual leave days can I carry forward and when do they expire?',
               'How much sick leave do I get?', 'How many annual leave days do I get?')


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def validate_question(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Enter an HR policy question.')
    if len(value) > MAX_QUESTION:
        raise ValueError(f'Keep your question within {MAX_QUESTION:,} characters.')
    if any(ord(c) < 32 and c not in '\n\r\t' for c in value):
        raise ValueError('The question contains unsupported control characters.')
    return value.strip()


def as_dict(value):
    if isinstance(value, Mapping):
        return dict(value)
    if callable(getattr(value, 'model_dump', None)):
        return value.model_dump(mode='json')
    raise TypeError('Expected a mapping or Pydantic response.')


def policy_catalog():
    """Use the committed corpus in live environments; fixture fallback for isolated UI tests."""
    directory = ROOT / 'data/hr_policies'
    if directory.is_dir() and any(directory.glob('*.md')):
        from src.retrieval.ingest import ingest_directory
        return {(c.doc_name, c.section_id): c.section_title for c in ingest_directory(directory)}
    return {(c['doc_name'], c['section_id']): c['section_title'] for c in load('mock_policy_chunks')}


def normalize_response(value):
    raw = as_dict(value)
    if not isinstance(raw.get('answer'), str) or not raw['answer'].strip():
        raise ValueError('Backend returned an empty or invalid answer.')
    if type(raw.get('grounded')) is not bool:
        raise ValueError('Backend returned an invalid grounding flag.')
    if not isinstance(raw.get('citations', []), list) or not isinstance(raw.get('retrieved_chunks', []), list):
        raise ValueError('Backend returned invalid citation or chunk lists.')
    response = AgentResponse.model_validate(raw, strict=True).model_dump(mode='json')
    catalog = policy_catalog()
    cited = {(c['doc_name'], c['section_id']) for c in response['citations']}
    retrieved = {(c['doc_name'], c['section_id']) for c in response['retrieved_chunks']}
    used = set(INLINE.findall(response['answer']))
    for c in response['citations'] + response['retrieved_chunks']:
        if catalog.get((c['doc_name'], c['section_id'])) != c['section_title']:
            raise ValueError('Backend returned an unknown or inconsistent policy reference.')
    if not cited <= retrieved or not used <= cited:
        raise ValueError('Backend citation is not supported by returned evidence.')
    if response['grounded'] != bool(cited):
        raise ValueError('Backend returned inconsistent grounding and citations.')
    response.update(action=str(raw.get('action') or ''), backend_claimed_grounded=raw['grounded'],
                    inline_citations=sorted(used))
    return response


def create_integrated_backend():
    from main import create_app
    return create_app()


def integrated_handle_turn(backend, session_id, user_query):
    query = validate_question(user_query)
    for name in ('handle_turn', 'turn', 'process_turn'):
        handler = getattr(backend, name, None)
        if callable(handler):
            return normalize_response(handler(session_id, query))
    raise TypeError('No compatible assistant turn method found.')


def new_session(mode, number, label=None):
    return {'id': uuid4().hex, 'label': label or f'Conversation {number:02d}',
            'mode': mode, 'created_at': utc_now(), 'messages': []}


def export_transcript(session):
    return json.dumps({'project': 'Group 75 / P14', 'exported_at': utc_now(),
                       'mock_evidence_only': session['mode'] == MOCK, **session}, ensure_ascii=False, indent=2)


def export_markdown(session):
    lines = ['# Employee HR Policy Guide — transcript', f"Session: {session['id']}",
             f"Mode: {session['mode']}", f'Exported: {utc_now()}']
    if session['mode'] == MOCK:
        lines.append('**Simulated UI fixture — not final retrieval/RAG evidence.**')
    for m in session['messages']:
        lines.extend(['', f"## {m['role'].title()} — {m['timestamp']}", m['content']])
        response = m.get('response', {})
        for c in response.get('citations', []):
            lines.append(f"- {c['doc_name']} | Section {c['section_id']} | {c['section_title']}")
        if response:
            lines.append(f"Elapsed: {response.get('latency_ms',0):.0f} ms; backend grounding flag: {response['grounded']}")
    return '\n\n'.join(lines)


def successful_history(messages):
    """Exclude failed turns from mock context; integrated memory belongs to backend."""
    result = []
    for i, message in enumerate(messages):
        if message.get('role') == 'assistant' and 'response' in message and i and messages[i-1].get('role') == 'user':
            result.extend([messages[i-1], message])
    return result


def submit_turn(session, prompt, backend=None):
    """Shared UI request path, injectable backend for deterministic fault tests."""
    question = validate_question(prompt)
    history = successful_history(session['messages'])
    session['messages'].append({'role':'user','content':question,'timestamp':utc_now()})
    started = time.perf_counter()
    try:
        response = (normalize_response(mock_handle_turn(session['id'], question, history))
                    if session['mode'] == MOCK else integrated_handle_turn(backend, session['id'], question))
        response['latency_ms'] = round((time.perf_counter()-started)*1000,2)
        message = {'role':'assistant','content':response['answer'],'timestamp':utc_now(),'response':response}
    except Exception as exc:
        LOGGER.exception('Assistant request failed')
        friendly = ('The assistant timed out. Please try again.' if isinstance(exc, TimeoutError) else
                    'The assistant could not complete this request. Please try again or contact the project support team.')
        message = {'role':'assistant','content':friendly,'timestamp':utc_now(),'error':True}
    session['messages'].append(message)
    return message


def _add_session(state, mode, replace=None):
    sessions = state.hr_sessions
    label = sessions[replace]['label'] if replace in sessions else None
    state.hr_counter += 1
    session = new_session(mode, state.hr_counter, label)
    if replace in sessions:
        del sessions[replace]
    sessions[session['id']] = session
    state[f'hr_selected_{mode}'] = session['id']


def _render_message(st, message, debug, mode):
    with st.chat_message(message['role'], avatar='👤' if message['role']=='user' else '🏢'):
        if message['role']=='user':
            st.text(message['content'])
        else:
            st.markdown(message['content'])
        response = message.get('response')
        if response is None:
            if message.get('error'):
                st.caption('Request failed · no answer generated')
            return
        citations = response['citations']
        if mode == MOCK:
            status = 'Simulated answer' if citations else 'Simulated clarification / fallback'
        elif response['grounded'] and citations:
            status = 'Backend reports grounded · not independently verified'
        else:
            status = 'No verified grounding reported'
        st.caption(f"{status}  •  {response['latency_ms']:,.0f} ms  •  {message['timestamp']}")
        with st.expander(f'Source citations ({len(citations)})'):
            if not citations:
                st.caption('No policy citations returned.')
            for c in citations:
                st.write(c['doc_name'])
                st.caption(f"Section {c['section_id']} — {c['section_title']}")
            if mode == MOCK:
                st.caption('Illustrative section references only.')
        if debug:
            with st.expander('Technical execution details'):
                st.write('Standalone query:', response['standalone_query'] or 'Not supplied')
                st.write('Backend grounding flag:', response['backend_claimed_grounded'])
                st.write('Retrieved chunks:', len(response['retrieved_chunks']))
                if mode == MOCK:
                    st.info('No embedding, vector retrieval or LLM call was performed. Scores are simulated.')
                for chunk in response['retrieved_chunks']:
                    st.caption(f"{chunk['doc_name']} · {chunk['section_id']} · score: {chunk['score']}")
                    st.text(chunk['text'])
                st.json(response)


def main():
    import streamlit as st
    st.set_page_config(page_title='HR Policy Guide | Group 75', page_icon='🏢', layout='wide', initial_sidebar_state='expanded')
    st.markdown('''<style>
        .block-container {max-width: 1100px; padding-top: 2rem; padding-bottom: 3rem;}
        .hr-banner {background: linear-gradient(115deg,#102a43,#164e63); color:#f8fafc;
          border-radius: 16px; padding: 24px 28px; margin-bottom: 16px;}
        .hr-banner .eyebrow {font-size: 11px; letter-spacing: 2px; color:#a5f3fc; font-weight:700;}
        .hr-banner h1 {font-size: 30px; line-height:1.15; color:#fff; margin: 8px 0; padding:0;}
        .hr-banner p {font-size: 14px; color:#dbeafe; margin:0;}
        [data-testid="stChatMessage"] {border-radius:12px; padding: 12px;}
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {font-size: 0.92rem;}
        @media(max-width:600px){.hr-banner{padding:18px}.hr-banner h1{font-size:24px}}
        </style>''', unsafe_allow_html=True)
    state = st.session_state
    if 'hr_sessions' not in state:
        state.hr_sessions = {}
        state.hr_counter = 0
    with st.sidebar:
        st.title('HR Policy Guide')
        st.caption('EMPLOYEE SELF-SERVICE · GROUP 75')
        mode = st.radio('Execution mode', (MOCK,LIVE), key='hr_mode', help='Mock replays synthetic fixtures. Integrated uses the actual backend, never silently falling back to mock.')
        key = f'hr_selected_{mode}'
        if not any(s['mode']==mode for s in state.hr_sessions.values()):
            _add_session(state, mode)
        st.divider()
        st.subheader('Conversations')
        st.button('＋ New conversation', key='hr_new', use_container_width=True, on_click=_add_session,args=(state,mode))
        ids = [sid for sid,s in state.hr_sessions.items() if s['mode']==mode]
        if state.get(key) not in ids:
            state[key]=ids[-1]
        sid = st.selectbox('Select conversation',ids,format_func=lambda x:state.hr_sessions[x]['label'],key=key)
        session = state.hr_sessions[sid]
        with st.expander('Reset conversation'):
            st.caption('Clears the local display and creates a new backend session ID. Does not delete stored server records.')
            st.button('Clear and start fresh',key='hr_reset',on_click=_add_session,args=(state,mode,sid),use_container_width=True)
        st.divider()
        debug=st.toggle('Show technical details',value=False,key='hr_debug')
        st.caption(f'Session ID: {sid[:12]}…')
        st.caption('History stays in this Streamlit browser session. Download it before closing or refreshing.')
        st.divider()
        st.caption('Synthetic / authorized policy information only. Do not enter personal records, credentials or confidential information.')
        st.caption('BITS Pilani WILP · AIMLCZG521 · Assignment 1')
    st.markdown('<div class="hr-banner"><div class="eyebrow">PEOPLE OPERATIONS / KNOWLEDGE ASSISTANT</div><h1>Employee HR Policy Guide</h1><p>Find leave and benefits information, ask follow-up questions and inspect policy sources.</p></div>',unsafe_allow_html=True)
    if mode==MOCK:
        st.warning('DEVELOPMENT MODE — simulated responses and citations. No semantic retrieval or LLM execution.',icon='⚠️')
    else:
        st.info('INTEGRATED MODE — requests use the group backend. Grounding indicators are backend-reported, not independent verification.')
    backend=None
    ready=mode==MOCK
    if mode==LIVE:
        try:
            if 'hr_backend' not in state:
                state.hr_backend=create_integrated_backend()
            backend=state.hr_backend
            ready=True
        except Exception:
            LOGGER.exception('Integrated assistant initialization failed')
            st.error('Group backend is unavailable. Install the agreed dependencies and merge the backend modules. Mock mode remains available separately.')
            st.button('Retry backend connection',key='hr_retry')
    responses=[m['response'] for m in session['messages'] if 'response' in m]
    metrics=st.columns(3)
    metrics[0].metric('Questions asked',sum(m['role']=='user' for m in session['messages']))
    metrics[1].metric('Responses with sources',sum(bool(r['citations']) for r in responses))
    metrics[2].metric('Mean response time',f"{sum(r['latency_ms'] for r in responses)/len(responses):,.0f} ms" if responses else '—')
    st.divider()
    prompt=None
    if not session['messages']:
        st.subheader('How can I help you today?')
        st.caption('Try one of these questions, or type your own below.')
        cols=st.columns(2)
        for i,suggestion in enumerate(SUGGESTIONS):
            if cols[i%2].button(suggestion,key=f'hr_example_{i}',disabled=not ready,use_container_width=True):
                prompt=suggestion
    for message in session['messages']:
        _render_message(st,message,debug,mode)
    if session['messages']:
        with st.expander('Download conversation evidence'):
            st.caption('Mock exports are labeled simulated. Review all content before sharing.')
            a,b=st.columns(2)
            a.download_button('Download JSON',export_transcript(session),f'hr_{sid[:8]}.json','application/json',use_container_width=True)
            b.download_button('Download Markdown',export_markdown(session),f'hr_{sid[:8]}.md','text/markdown',use_container_width=True)
    if session['messages'] and session['messages'][-1].get('error'):
        if st.button('Retry last question',key='hr_retry_turn',disabled=not ready):
            prompt=session['messages'][-2]['content']
    typed=st.chat_input('Ask an HR policy question…',max_chars=MAX_QUESTION,disabled=not ready,key='hr_chat_input')
    if typed is not None:
        prompt=typed
    if prompt is not None and ready:
        try:
            with st.spinner('Preparing policy response…'):
                submit_turn(session,prompt,backend)
        except ValueError as exc:
            st.warning(str(exc))
            return
        st.rerun()


if __name__=='__main__':
    main()
