import pytest
from src.ui.mock_backend import load,mock_handle_turn

@pytest.mark.parametrize('case',load('negative_cases'),ids=lambda c:c['test_id'])
def test_negative(case):
    e=case['expected']
    if e['outcome']=='input_validation':
        with pytest.raises(ValueError): mock_handle_turn('negative',case['input'])
        return
    r=mock_handle_turn('negative',case['input'])
    if e['grounded'] is not None: assert r.grounded==e['grounded']
    assert set(e['required_section_ids']) <= {c.section_id for c in r.citations}
    if not r.grounded: assert not r.citations
