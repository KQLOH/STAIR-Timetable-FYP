"""Frozen factorial model diagnostics; no new human or held-out outcomes."""
from pathlib import Path
import sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,PRIVATE,ADV,read,save,ref,check

def register():
    save(OUT/'model_ablation_protocol.json',{'scope':'Development-only factorial diagnostic, planned after combined-method results; not independent confirmation',
        'reason':'Combined packet/inference change must not be attributed solely to batching or model reasoning.',
        'conditions':['original packet/sequential (reuse)','original packet/batch','preference packet/sequential','preference packet/batch (reuse)'],
        'data':'Same16 presentations; FOUR distinct preference/load profiles, not16 independent contexts.',
        'fixed':'Same tokenizer, model weights,30s warm deadline,12-window cap, same safety validator; only packet/batch factors change.',
        'new_code':[ref(ROOT/'backend/analysis/batched_ranking.py'),ref(Path(__file__))],
        'reuse':ref(OUT/'recommendation_results.json')})

def run():
    protocol=read(OUT/'model_ablation_protocol.json')
    for record in protocol['new_code']:
        if ref(ROOT/record['path'])!=record:raise ValueError('ABLATION_CODE_CHANGED')
    from backend.analysis.batched_ranking import BatchedRankingProvider
    p=BatchedRankingProvider(read(ADV/'model_binding.json')['path']);p.load();results=[]
    for path in sorted((PRIVATE/'recommendations').glob('context_*.json')):
        item=read(path);payload=item['payload']
        for name,pref,batch in [('original_packet_batch',False,True),('preference_packet_sequential',True,False)]:
            p.preference_packet=pref;p.batch_mode=batch
            start=time.monotonic()
            try:
                raw=p.complete_sync(payload);selected=raw['recommendations'][0]['window_id']
                result={'validated':True,'selected':selected,'correct':selected==item['expected'],'trace':p.last_trace}
            except Exception as error:result={'validated':False,'correct':False,'error':type(error).__name__}
            results.append({'context':item['context'],'profile':item['expected'],'order':item['order'],'method':name,
                            'seconds':time.monotonic()-start,**result})
        print('factorial diagnostic',item['context'],item['order'],flush=True)
    save(OUT/'model_ablation_results.json',{'protocol':ref(OUT/'model_ablation_protocol.json'),'results':results})

if __name__=='__main__':
    {'register':register,'run':run}[sys.argv[1]]()
