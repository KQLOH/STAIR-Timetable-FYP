"""Portable private review bundles with unchanged masked outputs, no answer key."""
from pathlib import Path
import sys,json,shutil,zipfile,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import OUT,PRIVATE,read,save,ref,sha
from tools.research_review_workflow import TEMPLATE


def main():
    import pypdfium2 as pdfium
    old=ROOT/'data/private_review/Research_Phase3_20261201/Human_Review'
    manifest=read(PRIVATE/'Human_Review_Workflow/Researcher_Import_Manifest_PRIVATE.json')
    cohort=read(ROOT/'outputs/Chapter56_Experiment_Handover/PRE01_Final_Closure/complete_schedule_manifest_v1.json')['schedules']
    original=ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf'
    source=pdfium.PdfDocument(original);selected=pdfium.PdfDocument.new()
    pages=[int(s['source_page_ids'][0].split('_')[1])-1 for s in cohort]
    selected.import_pages(source,pages=pages)
    target=PRIVATE/'selected20_reference_pages.pdf';selected.save(target)
    matches=[]
    for i,p in enumerate(pages):
        a=source[p];b=selected[i];ra=a.render(scale=.5);rb=b.render(scale=.5)
        matches.append(ra.to_pil().tobytes()==rb.to_pil().tobytes())
        ra.close();rb.close();a.close();b.close()
    selected.close();source.close()
    if not all(matches):raise ValueError('REFERENCE_PAGE_RENDER_CHANGED')
    results=[]
    for role in manifest['roles']:
        folder=PRIVATE/'Portable_Reviews'/role['role'];folder.mkdir(parents=True,exist_ok=True)
        (folder/'context').mkdir();(folder/'outputs').mkdir()
        data={k:v for k,v in role.items() if k!='source_bindings'}
        data['items']=[]
        if role['kind']=='claims':
            (folder/'sources').mkdir();shutil.copy2(target,folder/'sources/selected20_reference_pages.pdf')
        for item in role['items']:
            row=dict(item);mid=item['caption'].split(' — ')[0]
            context=old/f'Context_{mid}.html';dest=folder/'context'/context.name
            if not dest.exists():shutil.copy2(context,dest)
            row['context']='context/'+context.name
            if role['kind']=='claims':
                row['output']='sources/selected20_reference_pages.pdf#page='+str(int(mid[1:]))
            else:
                name=Path(item['output']).name;src=old/name;dest=folder/'outputs'/name
                shutil.copy2(src,dest);assert sha(src)==sha(dest)
                row['output']='outputs/'+name
            data['items'].append(row)
        with (folder/'Start_Review.html').open('x',encoding='utf-8') as stream:
            stream.write(TEMPLATE.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
        (folder/'Instructions.txt').write_text('Extract this whole folder. Open Start_Review.html in a browser. No server or login is needed. Enter only your own actual judgements and eligibility; no dates or scores are supplied. Save/export drafts or completed entries asJSON and return the file to the researcher. Do not consult another reviewer. Source/output content is unchanged; identity masking is imperfect because content may reveal the condition. The source-reference dates are controlled test assumptions. Do not redistribute private review files publicly.\n',encoding='utf-8')
        archive=folder.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(folder.rglob('*')):
                if path.is_file():bundle.write(path,path.relative_to(folder))
        results.append({'role':role['role'],'items':len(role['items']),'archive':ref(archive),
            'start':ref(folder/'Start_Review.html'),'binding_id':role['binding_id'],
            'private_condition_key_included':False,'machine_judgements_included':False})
    save(OUT/'Portable_Review_Bundles.json',{'bundles':results,'new_human_answers':0,'source_outputs_unchanged':True,
        'reference_page_provenance':{'original':ref(original),'selected':ref(target),
            'case_to_original_pages':[{'case':f'M{i+1:02d}','original_page':p+1,'bundle_page':i+1} for i,p in enumerate(pages)],
            'same_renderer_pixel_matches_at_scale_half':sum(matches),'pages_checked':20},
        'actual_review_status':'All blank; no human evidence fabricated. Give primary bundles to two eligible raters; active-comparator supplements only under applicable scope. Checker receives517context-bound assertions and the20source pages, not the1474repeated items.'})

if __name__=='__main__':main()
