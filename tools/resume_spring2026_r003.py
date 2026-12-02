"""Resume unchanged frozen R003 code without overwriting completed MC artifacts.

Only create-or-verify output I/O is adapted. Scientific calculations, source
guards, sandbox permissions, approvals and persistence code stay unchanged.
"""
import csv
import importlib.util
import io
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('frozen_r003_runner',ROOT/'tools/spring2026_r003.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
original_save=runner.save;original_csv=runner.csv_save;original_np=np.savez_compressed

def save(path,obj):
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8'))!=obj:raise ValueError('Completed JSON artifact differs')
        return
    original_save(path,obj)

def csv_save(path,rows):
    if path.exists():
        text=io.StringIO(newline='');writer=csv.DictWriter(text,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        if path.read_bytes()!=text.getvalue().encode('utf-8'):raise ValueError('Completed CSV artifact differs')
        return
    original_csv(path,rows)

def np_save(path,**arrays):
    if path.exists():
        with np.load(path) as old:
            if set(old.files)!=set(arrays) or any(not np.array_equal(old[key],np.asarray(value)) for key,value in arrays.items()):
                raise ValueError('Completed ranking matrix differs')
        return
    original_np(path,**arrays)

runner.save=save;runner.csv_save=csv_save;np.savez_compressed=np_save
runner.execute()
