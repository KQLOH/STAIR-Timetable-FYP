"""Source-input context and masked presentation order; no human ratings generated."""
from pathlib import Path
import html,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase3 import OUT,PRIVATE,read,save,ref


def main():
    folder=PRIVATE/'Human_Review';items=[]
    for path in sorted((PRIVATE/'cohort').glob('M*.json')):
        record=read(path);mid=record['masked_id'];payload=record['payload']
        # Source/input context is identical for all three outputs. No brand/key,
        # model scores or AI-proposed usefulness marks are shown to raters.
        context={k:payload[k] for k in ('scope','busy_intervals','availability_intervals','buffer_minutes','term_bounds')}
        context['explicit_soft_preferences']=payload.get('preferences',[])
        context['note']='No explicit soft preference was supplied for these historical requests. Do not infer personal preferences.'
        name=f'Context_{mid}.html'
        page='<!doctype html><meta charset="utf-8"><title>Shared case context</title><style>body{font:17px system-ui;max-width:900px;margin:30px auto}pre{white-space:pre-wrap}</style>'
        page+=f'<h1>Shared context — {mid}</h1><p>Use this same source-derived busy schedule and declared availability when assessing all three outputs. No real calendar action is requested.</p><pre>'+html.escape(json.dumps(context,indent=2))+'</pre>'
        with (folder/name).open('x',encoding='utf-8') as stream:stream.write(page)
        # Random condition-to-letter assignment was frozen before human review.
        # Present A/B/C, not condition insertion order in the unscored CSV.
        items.append(f'<li>{mid}: <a href="{name}">shared context</a> — '+
                     ' / '.join(f'<a href="Case_{mid}_{label}.html">output {label}</a>' for label in ('A','B','C'))+'</li>')
    with (folder/'Start_Review.html').open('x',encoding='utf-8') as stream:
        stream.write('<!doctype html><meta charset="utf-8"><title>Masked review</title><style>body{font:18px/1.7 system-ui;max-width:1000px;margin:35px auto}</style><h1>Actual independent review</h1><p>First read Reviewer_Instructions.md. For each case read the shared context, then outputs A, B, C in that order. Conditions were assigned random letters before review. Enter your own score/reason in the CSV by case and letter, not its physical row order. Do not consult the condition key. All scores are blank.</p><ol>'+''.join(items)+'</ol>')
    note='''# Cohort interpretation and human presentation clarification

The20 historical frozen requests contain declared availability but no explicit soft-preference intervals. Accordingly, the9/20 versus20/20 policy-optimality comparison measures minimum scheduled-day load among allowed windows, with all ties accepted. It is not an empirical preference-satisfaction result. The original availability, buffers and term guards were still enforced. The Phase2 four-profile preference stress test remains a separately labelled synthetic result; this cohort cannot establish its generalisation to explicit personal preferences.

Human usefulness is still unmeasured. The original120 rating rows were never filled. Start_Review.html now supplies identical source-derived busy/availability context to all conditions, and directs raters to A/B/C order. The already frozen random condition-to-letter mapping determines condition presentation; the CSV's insertion order must not be used as a presentation order. No observed human outcomes informed this clarification. Original unscored files and review history are preserved.

All new formal execution remains unavailable pending the genuinely new source-first verified cohort and applicable prospective release. RQ4 is retained as core, but no added AI usefulness has yet been demonstrated. Further prompt selection on these20 exposed results is deliberately stopped.
'''
    with (OUT/'Cohort_Interpretation_Clarification.md').open('x',encoding='utf-8') as stream:stream.write(note)
    save(OUT/'human_context_manifest.json',{'clarification':ref(OUT/'Cohort_Interpretation_Clarification.md'),
        'review_start':ref(folder/'Start_Review.html'),'contexts':[ref(p) for p in sorted(folder.glob('Context_*.html'))],
        'actual_ratings':0,'ratings_modified':False,'key_hidden_from_raters':True})

if __name__=='__main__':main()
