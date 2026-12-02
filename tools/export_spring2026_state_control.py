"""Publish completed state-class control without changing the primary verdict."""
import shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.spring2026_corrected_execution import OUT,H,PRIVATE,read,save,ref
from tools.summarize_spring2026_corrections import csvfile
def main():
    result=read(OUT/'R003/existing_correct_state_results.json');primary=read(OUT/'R003/results.json')
    assert result['results']['P1']['common_rows']==result['results']['B4']['common_rows']==716
    assert primary['H3']=='NOT_SUPPORTED'
    rows=[]
    for condition,values in [('original_empty_import',primary['calendar']),('existing_correct_control',result['results'])]:
        for policy,data in values.items():rows.append({'condition':condition,'policy':policy,'harmful':data.get('harmful',data.get('harmful_final_states')),
            'common_rows':data['common_rows'],'HFSL':data['HFSL'],'status':'Primary corrective evaluation' if condition=='original_empty_import' else 'Supplementary post-exposure registered state-class control'})
    csvfile(OUT/'R003/state_condition_comparison.csv',rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4.8));labels=['New import\nP1','New import\nB4','Existing correct\nP1','Existing correct\nB4']
    bars=ax.bar(labels,[r['HFSL'] for r in rows],color=['#315c83','#b26c42','#315c83','#b26c42'])
    for bar,row in zip(bars,rows):ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+.003,f'{row["harmful"]}/716\n{row["HFSL"]:.2%}',ha='center')
    ax.set(ylim=(0,.14),ylabel='Common-ledger harmful final-state rate',title='Calendar-state dependence; same716 rows and fixed policies')
    fig.tight_layout();fig.savefig(OUT/'R003/5_3_state_condition_comparison.png',dpi=200);plt.close(fig)
    p=result['results']['P1'];b=result['results']['B4'];ci=result['paired_95_group_bootstrap_CI']
    paragraph=f'''\n\n## Required R003 calendar state-class completion — secondary, not a replacement gate\n\n`R003/existing_correct_state_results.json` and `R003/state_condition_comparison.csv` complete the original KEEP_CORRECT state class on all716 frozen rows/65 pages, using the same cached predictions, frozen configuration/threshold and adapter/approval rules. Every initial calendar value was generated from frozen source-reference cases; no prediction supplied an initial value, no row was selected for a favourable result, and no institutional calendar history is claimed. The registry and execution-adapter release were recorded before this condition ran.\n\nP1 has{p['harmful']}/716 harmful states ({p['HFSL']:.6%}); B4 has{b['harmful']}/716 ({b['HFSL']:.6%}). P1-minus-B4={result['P1_minus_B4_HFSL']:.6f}, paired64-source-group95% interval{ci} (10,000 draws, PCG64 seed20260905). This is a supplementary post-exposure condition. **The original primary H3 remains NOT_SUPPORTED**, with74/716 harmful states for both policies in the initially empty calendar. Do not substitute this condition to declare primary H3 supported or pool the two repeated-state conditions as independent samples.\n\nExplain the mechanism in5.3.2/5.6/5.7: withholding an incorrect update preserves an existing correct event, but withholding a required first import leaves a harmful missing event. All-positive expected-event rows with an empty initial calendar and independent identities give a limited opportunity for pure withholding to improve binary HFSL; equal primary rates are not a general policy-ineffectiveness finding. The current planner also updates provenance on source-correct older revisions; report actual metadata update/confirmation counts. The supplementary condition completes a missing registered state control, changes no source Gold, model or criterion, and does not supply fresh untouched confirmatory evidence.\n'''
    with (OUT/'Document_Chat_Writing_Instructions.md').open('a',encoding='utf-8') as f:f.write(paragraph)
    with (H/'Final_Technical_Report.html').open('a',encoding='utf-8') as f:f.write(f'<h2>Registered calendar state-class control</h2><p>On existing-correct source-derived initial calendars, P1 has{p["harmful"]}/716 harmful states ({p["HFSL"]:.4%}) versus B4{b["harmful"]}/716 ({b["HFSL"]:.4%}); paired group95% difference interval{ci}. The primary initially-empty H3 result remains NOT_SUPPORTED (74/716 for both). No original result, parameter, Gold value or decision criterion is replaced. This is a supplementary post-exposure state-class control, not institutional calendar history or an independent new sample.</p><img alt="Calendar state dependence" src="Post_Exposure_Correction_20261129/R003/5_3_state_condition_comparison.png">')
    # Current matrix remains primary-rule based; add the new limited answer.
    with (H/'RQ_RO_Evidence_Gap_Matrix.md').open('a',encoding='utf-8') as f:f.write(f'\n\nR003 registered KEEP_CORRECT secondary control: P1{p["harmful"]}/716 versus B4{b["harmful"]}/716, paired group95% difference interval{ci}. This qualifies the RQ3 explanation by initial state; it does not replace the primary H3 non-support. See R003/existing_correct_state_results.json in the corrective directory.\n')
    statuses=read(OUT/'correction_stage_status.json')
    for r in statuses:
        if r['id']=='R003':
            r['work']=f'Primary HFSL74/716 both. KEEP_CORRECT control:P1{p["harmful"]}/716,B4{b["harmful"]}/716.'
            r['release']='Primary H3 NOT_SUPPORTED; supplementary post-exposure state result kept separate.'
    save(OUT/'state_control_stage_status.json',statuses)
    dest=PRIVATE/'implementation_snapshot/tools/spring2026_existing_state_control.py';shutil.copy2(Path(__file__).with_name('spring2026_existing_state_control.py'),dest)
    save(OUT/'reproducibility_existing_state_addendum.json',{'source_snapshot':ref(dest),'execution_release':ref(OUT/'R000/existing_correct_state_release.json'),
        'commands':['python tools/spring2026_existing_state_control.py (native local journal permissions)','python tools/export_spring2026_state_control.py'],
        'original_code_freeze_and_primary_results_unchanged':True})
    print({'primary_H3':primary['H3'],'secondary_P1':p,'secondary_B4':b,'difference_CI':ci},flush=True)
if __name__=='__main__':main()
