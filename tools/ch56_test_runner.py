"""Retain baseline/current full-suite logs and structured failure identities."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ch56_experiments import OUT, save, versions, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('condition',choices=['baseline','current'])
    parser.add_argument('--label',default='sandbox')
    args=parser.parse_args()
    out=OUT/'tests'/f'{args.condition}_{args.label}'
    out.mkdir(parents=True,exist_ok=True)
    if args.condition=='baseline':
        cwd=OUT/'baseline_source'
        if not cwd.exists():
            archive=subprocess.check_output(['git','archive','--format=tar','HEAD'],cwd=ROOT)
            cwd.mkdir()
            with tarfile.open(fileobj=BytesIO(archive)) as tar:
                tar.extractall(cwd,filter='data')
    else:cwd=ROOT
    (cwd/'data/temp').mkdir(parents=True,exist_ok=True)
    save(out/'plan.json',{**versions(),'condition':args.condition,'test_cwd':str(cwd),
         'command':[sys.executable,'-B','-m','unittest','discover','-s','tests','-v']})
    with (out/'unittest.log').open('x',encoding='utf-8') as log:
        result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],
            cwd=cwd,stdout=log,stderr=subprocess.STDOUT,text=True)
    text=(out/'unittest.log').read_text(encoding='utf-8')
    run=re.findall(r'Ran (\d+) tests? in ([\d.]+)s',text)
    failures=re.findall(r'^(FAIL|ERROR): (.+)$',text,re.M)
    final=[line for line in text.splitlines() if line.startswith(('FAILED (','OK (','OK'))]
    summary={'condition':args.condition,'label':args.label,'exit_code':result.returncode,
        'tests_run':int(run[-1][0]) if run else None,'seconds':float(run[-1][1]) if run else None,
        'result_line':final[-1] if final else None,'failures':[{'type':k,'test':v} for k,v in failures],
        'log_sha256':sha(out/'unittest.log')}
    if args.condition=='current':
        r=subprocess.run(['node','tests/s4b_transport_checks.js'],cwd=ROOT,capture_output=True,text=True)
        (out/'node_security.log').write_text(r.stdout+r.stderr,encoding='utf-8')
        summary['node_security_exit_code']=r.returncode
    save(out/'summary.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='failures'}),flush=True)


if __name__=='__main__':main()
