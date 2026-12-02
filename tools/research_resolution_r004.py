"""Close missing SUCCESS-response cache checks; no rerun of old error probes."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from tools.research_execution_resolution import OUT,save,ref


def main():
    from fastapi.testclient import TestClient
    from backend.main import app
    from backend.analysis.grounded import GroundedAnalyser
    from test_grounded_analysis import request,FakeProvider
    q,authority,_=request();mock=FakeProvider();mock.execution_location='LOCAL'
    names=('m7_completeness_authority','m7_grounded_service');before={n:getattr(app.state,n,None) for n in names}
    result=[]
    try:
        app.state.m7_completeness_authority=authority;app.state.m7_grounded_service=GroundedAnalyser(mock)
        with TestClient(app) as client:
            for route,body in [('/api/analysis/v1/analyze',q.model_dump(mode='json')),
                               ('/api/analysis/v1/grounded',{'analysis':q.model_dump(mode='json'),'allow_provider':True})]:
                response=client.post(route,json=body);response.raise_for_status()
                assert response.status_code==200 and response.headers.get('Cache-Control')=='no-store'
                if route.endswith('grounded'):assert response.json()['grounded']['status']=='VALIDATED'
                result.append({'route':route,'HTTP':response.status_code,'cache_control':response.headers.get('Cache-Control'),
                               'grounded_status':response.json().get('grounded',{}).get('status')})
    finally:
        for n,value in before.items():setattr(app.state,n,value)
    save(OUT/'R004_New_Success_Path_Privacy_Results.json',{'classification':'ACTUAL_LOCAL_CONTROLLED_R004_VERIFICATION',
        'new_checks':result,'passed':len(result),'existing_five_error_path_checks_reused_not_repeated':True,
        'provider':'IN_PROCESS_MOCK_NOT_QWEN_NOT_EXTERNAL_API','actual_model_calls':0,'external_requests':0,'calendar_writes':0,
        'fixture':'InventedSYNTHETIC_DEMO, test-only authority; no research Gold/human verification record created.',
        'limitation':'Confirms no-store on two successful analysis routes only. Not full privacy conformance, real institutional retrieval, screen-reader observation or an AI performance result.',
        'code':ref(Path(__file__)),'app':ref(ROOT/'backend/main.py')})
    print('R004 new success-path cache checks:2/2HTTP200,no-store; no model/external/calendar operation.')

if __name__=='__main__':main()
