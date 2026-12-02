"""Bounded frozen-parser compatibility on two excluded development sources."""
from pathlib import Path
import sys,json,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import OUT,PRIVATE,FINALPRIVATE,PUBLIC,DEST,read,save,ref


def print_materialised():
    import pdfplumber
    folder=DEST/'development_compatibility';folder.mkdir(exist_ok=True)
    rows=[];chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    for name in ('FA26-BCS-A','FA26-BCS-B'):
        source=PRIVATE/'standardiser_materialised'/(name+'.html');target=folder/(name+'_materialised.pdf')
        if target.exists():raise FileExistsError(target)
        command=[str(chrome),'--headless=new','--disable-gpu','--disable-background-networking','--disable-extensions',
            '--no-first-run','--no-pdf-header-footer','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
            '--user-data-dir='+str(ROOT/'tmp/confirmed_source_compatibility'),'--print-to-pdf='+str(target),source.as_uri()]
        process=subprocess.run(command,capture_output=True,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
        if process.returncode or not target.exists():
            save(folder/(name+'_print_failure.json'),{'code':process.returncode,'stderr':process.stderr.decode('utf-8',errors='replace')})
            raise RuntimeError('DEVELOPMENT_PDF_PRINT_FAILED')
        with pdfplumber.open(target) as document:
            rows.append({'source_class':name,'source':ref(source),'pdf':ref(target),'pages':len(document.pages),
                'text_characters':sum(len(p.extract_text() or '') for p in document.pages)})
    save(PUBLIC/'Development_Input_PDF_Materialisation.json',{'records':rows,'candidate_predictions':0,
        'scope':'Only the two excluded development sources; actual local browser print, not institutional PDF.'})


def check():
    import pypdfium2 as pdfium
    from backend.research.shared_grid_ocr import acquire
    from backend.research.stacked_grid_ocr import read_groups
    from backend.research.native_source import native_tokens
    import pdfplumber
    folder=DEST/'development_compatibility';rows=[]
    for name in ('FA26-BCS-A','FA26-BCS-B'):
        for condition,pdf in (('raw',FINALPRIVATE/'browser_print_renditions'/(name+'.pdf')),
                              ('materialised',folder/(name+'_materialised.pdf'))):
            doc=pdfium.PdfDocument(pdf)
            for i in range(len(doc)):
                page=doc[i];bitmap=page.render(scale=200/72);image=bitmap.to_pil().convert('RGB')
                path=folder/f'{name}_{condition}_{i+1}_200dpi.png';image.save(path)
                bitmap.close();high=page.render(scale=400/72);body=high.to_pil().convert('RGB');high.close();page.close()
                row={'source_class':name,'condition':condition,'physical_page':i+1,'source_pdf':ref(pdf),'raster':ref(path),'width':image.width,'height':image.height}
                try:
                    raw,sidecar,data=acquire(path)
                    save(folder/f'{name}_{condition}_{i+1}_ocr.json',{'document':raw.model_dump(mode='json'),'sidecar':sidecar.model_dump(mode='json')})
                    row['measured_grid']=sidecar.pages[0].grid
                    readings=read_groups(image,sidecar.pages[0],body_image=body,robust=True)
                    save(folder/f'{name}_{condition}_{i+1}_readings.json',readings)
                    row.update(status=readings['status'],regions=len(readings['regions']),axis_status=readings['axis']['status'],day_labels=len(readings['day_crops']))
                except Exception as error:
                    row.update(status='FAILED_FROZEN_INPUT_ACQUISITION',exception_type=type(error).__name__,exception=str(error))
                rows.append(row);print(name,condition,i+1,row['status'],row.get('exception',''),flush=True)
                image.close();body.close()
            doc.close()
    save(PUBLIC/'Actual_Development_Input_Compatibility.json',{'records':rows,
        'code':ref(Path(__file__)),'frozen_acquisition':ref(ROOT/'backend/research/stacked_grid_ocr.py'),
        'core_or_adapter_changed':False,'gold_values_used':False,'candidate_pages_accessed':0,
        'scope':'Frozen acquisition compatibility on excluded development sources only, not independent performance.'})


if __name__=='__main__':{'print':print_materialised,'check':check}[sys.argv[1]]()
