"""Print immutable captured HTML into clearly labelled browser renditions."""
from pathlib import Path
import sys,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,save,ref


def main():
    import pdfplumber
    chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not chrome.exists():raise FileNotFoundError('Existing Chrome is required; no dependency is installed.')
    sources=sorted((PRIVATE/'new_intake_sources').glob('*.html'))
    if '--probe' in sys.argv:sources=[p for p in sources if p.stem=='FA26-BCS-A']
    output=PRIVATE/'browser_print_renditions';output.mkdir(parents=True,exist_ok=True)
    profile=ROOT/'tmp/research_final_print_profile';records=[]
    for source in sources:
        target=output/(source.stem+'.pdf')
        if target.exists():
            if '--all' in sys.argv:continue
            raise FileExistsError(target)
        command=[str(chrome),'--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
                 '--disable-background-networking','--disable-extensions','--no-pdf-header-footer',
                 '--user-data-dir='+str(profile),'--print-to-pdf='+str(target),source.as_uri()]
        result=subprocess.run(command,timeout=45,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or not target.exists():raise RuntimeError('BROWSER_PRINT_FAILED:'+source.stem)
        with pdfplumber.open(target) as document:
            records.append({'source_class':source.stem,'source_html':ref(source),'derived_pdf':ref(target),
                'pages':len(document.pages),'native_text_characters':sum(len(p.extract_text() or '') for p in document.pages),
                'rendition':'Local Chrome print of captured official HTML, NOT an institution-issued PDF or a model prediction.'})
        print('printed source rendition',source.stem,flush=True)
    name='Browser_Print_Probe.json' if '--probe' in sys.argv else 'Browser_Print_Renditions.json'
    save(OUT/name,{'records':records,'source_html_unchanged':True,'prediction_calls':0,
                   'status':'Reference/source rendition preparation, not formal extraction evaluation.'})

if __name__=='__main__':main()
