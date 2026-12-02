"""One actual local model + FastAPI probe using an invented attested fixture."""
from pathlib import Path
import sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(1,str(ROOT/'tests'))
from tools.research_phase2 import OUT,PRIVATE,ADV,read,save,ref

if __name__=='__main__':
    save(OUT/'operational_probe_protocol.json',{'scope':'Synthetic fixture, actual model and API; no research approval, institutional source or calendar write',
        'code':ref(Path(__file__)),'provider':ref(ROOT/'backend/analysis/batched_ranking.py'),
        'checks':['cold readiness fails closed','consent still mandatory','warm actual API validates','local transport only']})
    from test_grounded_analysis import request
    from backend.main import app
    from backend.analysis.grounded import GroundedAnalyser
    from backend.analysis.batched_ranking import BatchedRankingProvider
    from fastapi.testclient import TestClient
    provider=BatchedRankingProvider(read(ADV/'model_binding.json')['path'])
    q,authority,_=request();app.state.m7_completeness_authority=authority
    app.state.m7_grounded_service=GroundedAnalyser(provider)
    with TestClient(app) as client:
        cold_response=client.post('/api/analysis/v1/grounded',json={'analysis':q.model_dump(mode='json'),'allow_provider':True})
        assert cold_response.json()['grounded']['status']=='NOT_EXECUTED'
        start=time.monotonic();provider.load();cold=time.monotonic()-start
        denied=client.post('/api/analysis/v1/grounded',json={'analysis':q.model_dump(mode='json'),'allow_provider':False})
        assert denied.json()['grounded']['reason']=='EXPLICIT_PROVIDER_CONSENT_REQUIRED'
        start=time.monotonic()
        response=client.post('/api/analysis/v1/grounded',json={'analysis':q.model_dump(mode='json'),'allow_provider':True})
        elapsed=time.monotonic()-start;body=response.json();state=body['grounded']
        assert response.status_code==200 and state['status']=='VALIDATED'
        assert state['external_calls']==0 and state['provider_calls']==1
        save(PRIVATE/'operational_api_response.json',body)
        result={'scope':'ACTUAL_API_WITH_SYNTHETIC_ATTESTED_INPUT','HTTP':response.status_code,'status':state['status'],
            'cold_readiness_blocked':True,'missing_consent_blocked':True,'external_calls':state['external_calls'],
            'provider_calls':state['provider_calls'],'recommendations':len(body['recommendations']),
            'claims':len(state['output']['claims']),'cold_load_seconds':cold,'warm_API_seconds':elapsed,
            'model_trace':provider.last_trace,'calendar_writes':0,'new_independent_research_claim':False}
        save(OUT/'operational_api_results.json',result);print(result)
