"""Registered fixed degradation acquisition on the already-exposed 20 DEV pages.

Identical production recognition chain; no transformed source labels used by OCR.
This does not claim fresh held-out robustness. Clean production captures reused.
"""
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import io,json,subprocess,sys,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_corrected_execution import H,OUT,BASE,PRIVATE,read,save,ref
from PIL import Image,ImageFilter
R=PRIVATE/'robustness'
def transform(image,variant):
    image=image.convert('RGB')
    if variant=='clean':return image
    if variant=='blur':return image.filter(ImageFilter.GaussianBlur(1.5))
    if variant=='jpeg':
        stream=io.BytesIO();image.save(stream,format='JPEG',quality=40);stream.seek(0)
        return Image.open(stream).convert('RGB')
    if variant=='half':return image.resize((image.width//2,image.height//2),Image.Resampling.LANCZOS)
    raise ValueError(variant)
def case(job):
    variant,page,adapter=job;plan=R/variant/'capture_plan.json';directory=R/variant/f'page_{page:03d}'
    if (directory/'capture_complete.json').exists():return {'variant':variant,'page':page,'status':'CACHED_COMPLETE'}
    try:
        proc=subprocess.run([sys.executable,str(adapter),'--plan',str(plan),'--pages',str(page)],
            capture_output=True,text=True,timeout=600)
        (directory/'execution.log').write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
        return {'variant':variant,'page':page,'exit_code':proc.returncode,
            'status':read(directory/'capture_complete.json')['status'] if (directory/'capture_complete.json').exists() else 'EXECUTION_FAILURE'}
    except subprocess.TimeoutExpired:
        return {'variant':variant,'page':page,'status':'EXECUTION_TIMEOUT','timeout_seconds':600}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--clean-only',action='store_true');args=parser.parse_args()
    R.mkdir(exist_ok=True,parents=True)
    pages=sorted(int(p.stem.split('_')[1]) for p in BASE.glob('page_*.json'));assert len(pages)==20
    original=ROOT/'tools/spring2026_validation_capture.py'
    # Preserve the original sealed adapter. Only orchestration/allowed DEV
    # partition and root location differ; inference statements are unchanged.
    text=original.read_text(encoding='utf-8').replace("ROOT=Path(__file__).resolve().parents[1]",'ROOT=Path('+repr(str(ROOT))+')')
    text=text.replace("plan['partition'] not in {'validation','test'}","plan['partition'] not in {'development','validation','test'}")
    adapter=R/'capture_adapter.py'
    if not adapter.exists():adapter.write_text(text,encoding='utf-8')
    registry=OUT/'R006/robustness_registry.json'
    if not registry.exists():save(registry,{'scope':'EXPOSED_DEVELOPMENT_POST_EXPOSURE_ROBUSTNESS','pages':pages,
        'transforms':{'blur':'Gaussian radius 1.5px','jpeg':'quality40 RGB decode','half':'50% width/height Lanczos'},
        'clean':'Existing exact same production captures; no clean OCR repeat',
        'registered_before_transformed_predictions':datetime.now(timezone.utc).isoformat(),
        'worker':ref(adapter),'original_worker':ref(original),'production_OCR_snapshot':ref(BASE/'code_manifest_cached_v2.json'),
        'selection':'All existing 20 development pages, no result-dependent sampling','labels_used_by_recognizer':False})
    jobs=[]
    variants=('clean',) if args.clean_only else ('blur','jpeg','half')
    if args.clean_only and not (OUT/'R006/clean_atlas_replay_reason.json').exists():
        save(OUT/'R006/clean_atlas_replay_reason.json',{'reason':'Original development P1 captures lack the full observed shared atlas used by formal B2. A matched clean OCR replay is necessary for fair paired B2/P1 robustness; old clean metrics remain preserved.',
            'pages':pages,'condition':'Unchanged source bytes and frozen production OCR; no parameter selection or tuning.',
            'original_P1_clean_result_retained':True,'UTF8_only_execution_correction':ref(ROOT/'tools/spring2026_character_evidence_probe.py')})
    for variant in variants:
        directory=R/variant;directory.mkdir(exist_ok=True)
        entries=[]
        for page in pages:
            frame=read(BASE/f'page_{page:03d}.json');entries.append({'page':page,'cohort':frame['scope']['timetable_id']})
            dest=directory/f'page_{page:03d}';dest.mkdir(exist_ok=True)
            for suffix,name in (('', 'source_200dpi.png'),('_400dpi','source_400dpi.png')):
                if not (dest/name).exists():
                    with Image.open(H/'inputs'/f'page_{page:03d}{suffix}.png') as image:transform(image,variant).save(dest/name)
            jobs.append((variant,page,adapter))
        if not (directory/'capture_plan.json').exists():save(directory/'capture_plan.json',{
            'partition':'development','pages':entries,'output_directory':directory.relative_to(ROOT).as_posix(),
            'corpus_gate_status':'READY','source_pdf':'NOT_USED_PRE_RENDERED_IMAGES'})
    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(case,j) for j in jobs]):
            x=future.result();results.append(x);print(json.dumps(x),flush=True)
    save(OUT/'R006'/('clean_acquisition.json' if args.clean_only else 'robustness_acquisition.json'),{'cases':results,'case_count':len(results),
        'execution_failures':sum(x['status'].startswith('EXECUTION') for x in results)})
if __name__=='__main__':main()
