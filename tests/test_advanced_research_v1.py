"""Source-independent defect and research-mechanism guards."""
from copy import deepcopy
import pytest
from backend.analysis.grounded import validate_output
from backend.baselines.template_v4 import PAIR
from backend.research.group_reliability import RidgeReliability

def example():
    p={'scope':{'start':'2026-11-30','end':'2026-11-30','timezone':'Asia/Kuala_Lumpur'},'facts':[],
        'allowed_windows':[{'window_id':'W1','start':'2026-12-01T09:00:00+08:00','end':'2026-12-01T10:00:00+08:00'}],
        'busy_intervals':[],'availability_intervals':[{'start':'2026-11-30T00:00:00+08:00','end':'2026-12-02T00:00:00+08:00'}],'buffer_minutes':15}
    return p,{'claims':[],'recommendations':[{'window_id':'W1','activity':'STUDY'}],'no_window':False}

def test_stale_allowlist_cannot_escape_analysis_scope():
    p,a=example()
    with pytest.raises(ValueError,match='horizon'):validate_output(a,p)

def test_stale_allowlist_cannot_escape_term_even_inside_scope():
    p,a=example();p['scope']['end']='2026-12-02';p['term_bounds']={'start':'2026-11-30','end':'2026-11-30'}
    with pytest.raises(ValueError,match='horizon'):validate_output(a,p)

def test_half_open_midnight_horizon_is_valid():
    p,a=example();p['allowed_windows'][0].update(start='2026-11-30T23:00:00+08:00',end='2026-12-01T00:00:00+08:00')
    assert validate_output(a,p)['recommendations']

def test_template_separator_noise_does_not_discard_source_clocks():
    match=PAIR.search('22 | 7:00 | | 7:30 |')
    assert match and match.groups()==('7:00','7:30')
    assert PAIR.search('not a clock') is None

def test_reliability_fit_only_uses_supplied_training_rows():
    import numpy as np
    x=np.array([[0.,1.],[.2,1.],[.8,1.],[1.,1.]])
    model=RidgeReliability().fit(x,[0,0,1,1]);before=model.record()
    predicted=model.predict([[100.,1.]])
    assert 0<=predicted[0]<=1 and model.record()==before
    assert model.predict([[1.,1.]])[0]>model.predict([[0.,1.]])[0]

def test_adaptive_binarization_uses_only_supplied_pixels_and_keeps_shape():
    from PIL import Image
    import numpy as np
    from backend.research.stacked_grid_ocr import adaptive_source_tile
    a=np.full((30,60),245,dtype='uint8');a[10:20,10:15]=20
    output=np.asarray(adaptive_source_tile(Image.fromarray(a)))
    assert output.shape==a.shape and set(np.unique(output))=={0,255}
    assert output[14,12]==0 and output[0,0]==255

def test_source_only_body_receives_requested_preprocessing(monkeypatch):
    from PIL import Image
    from backend.research import stacked_grid_ocr as module
    monkeypatch.setattr(module,'coordinate_bands',lambda *a,**k:([10+i*30 for i in range(26)],list(range(0,900,100)),'synthetic'))
    monkeypatch.setattr(module,'clock_axis',lambda *a,**k:{'status':'RESOLVED_UNIQUE','intervals':[]})
    monkeypatch.setattr(module,'identify_days',lambda *a,**k:{i:{} for i in range(1,5)})
    monkeypatch.setattr(module,'occupied_regions',lambda *a,**k:[])
    observed=[]
    def reader(*args,**kwargs):observed.append(kwargs['body_policy']);return {}
    monkeypatch.setattr(module,'crop_reader',reader)
    output=module.read_groups(Image.new('RGB',(1000,1000),'white'),None,robust=True,
        body_policy={**module.BODY_POLICY,'adaptive_binarization':'sauvola25-k02'})
    assert observed[0]['adaptive_binarization']=='sauvola25-k02'
    assert output['body_preprocessing']['adaptive_binarization']=='sauvola25-k02'

def test_literal_clock_baseline_does_not_require_separator_shapes():
    from backend.baselines.template_v4 import LiteralClockPair
    reader=LiteralClockPair()
    assert reader.findall('18 | 5:00 ) 5:30')==[('5:00','5:30')]
    assert reader.findall('5:00 5:30 6:00')==[]

def test_preference_rank_is_content_based_and_keeps_safety_validator():
    from backend.analysis.research_ranking import ranked_options,deterministic_choice
    p,_=example();p['scope']['end']='2026-12-02'
    p['allowed_windows'].append({'window_id':'W2','start':'2026-12-01T15:00:00+08:00','end':'2026-12-01T16:00:00+08:00'})
    p['preferences']=[{'start':'14:00','end':'17:00'}]
    assert deterministic_choice(ranked_options(p))=='W2'
    p['allowed_windows'].reverse()
    assert deterministic_choice(ranked_options(p))=='W2'
    p['busy_intervals']=[{'start':'2026-12-01T15:30:00+08:00','end':'2026-12-01T16:30:00+08:00'}]
    with pytest.raises(ValueError,match='buffered'):ranked_options(p)

def test_async_research_provider_uses_pointwise_contract_not_parent_letter_choice(monkeypatch):
    import asyncio
    from backend.analysis.research_ranking import ResearchRankingProvider
    from backend.analysis.local_choice import LocalChoiceProvider
    p,a=example();provider=ResearchRankingProvider('missing-model')
    monkeypatch.setattr(provider,'complete_ranked',lambda payload:{'pointwise':a})
    def forbidden(*args,**kwargs):raise AssertionError('Old letter-choice path reached')
    monkeypatch.setattr(LocalChoiceProvider,'complete_sync',forbidden)
    assert asyncio.run(provider.complete(p))==a

def test_research_provider_empty_case_does_not_recurse_or_load_model():
    from backend.analysis.research_ranking import ResearchRankingProvider
    p,_=example();p['allowed_windows']=[];p['availability_intervals']=[]
    provider=ResearchRankingProvider('missing-model')
    assert provider.complete_sync(p)['no_window'] and provider.model is None

def test_operational_local_provider_counters_and_validated_delivery(monkeypatch):
    import asyncio
    from test_grounded_analysis import request
    from backend.analysis.grounded import GroundedAnalyser
    from backend.analysis.research_ranking import ResearchRankingProvider,render
    q,authority,_=request();provider=ResearchRankingProvider('missing-model')
    monkeypatch.setattr(provider,'ready',lambda:True)
    monkeypatch.setattr(provider,'complete_ranked',lambda payload:{'pointwise':render(payload,payload['allowed_windows'][0]['window_id'])})
    result=asyncio.run(GroundedAnalyser(provider).run(q,authority,allow_provider=True))
    assert result['grounded']['status']=='VALIDATED'
    assert result['grounded']['external_calls']==0 and result['grounded']['provider_calls']==1
    assert result['external_calls'] is False and result['recommendations']
