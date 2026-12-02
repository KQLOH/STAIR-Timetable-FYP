"""Presentation-only update; no new research outcomes or human confirmations."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_rq4_assisted_review import FOLDER,OUT,TEMPLATE,read,save,ref


def update():
    archive=OUT/'Accept_All_UI_Change';manifest=read(FOLDER/'Import_Manifest.json');roles=[]
    for role in ('HS','KQ'):
        before=archive/(role+'_Review_before.html');text=before.read_text(encoding='utf-8')
        start=text.index('const DATA=')+len('const DATA=');end=text.index(';const $=',start)
        data=json.loads(text[start:end])
        assert data['binding_id']==manifest['binding_id'] and len(data['items'])==1761
        page=FOLDER/(role+'_Review.html')
        page.write_text(TEMPLATE.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')),encoding='utf-8')
        updated=page.read_text(encoding='utf-8');a=updated.index('const DATA=')+len('const DATA=');b=updated.index(';const $=',a)
        assert json.loads(updated[a:b])==data
        prior=next(r for r in manifest['roles'] if r['role']==data['role'])
        assert ref(before)['sha256']==prior['page']['sha256']
        roles.append({'role':data['role'],'original_page_preserved':ref(before),'updated_page':ref(page),
            'assessment_data_and_binding_unchanged':True})
    save(archive/'Accept_All_UI_Manifest.json',{'roles':roles,'assessment_binding_id':manifest['binding_id'],
        'original_import_manifest_preserved':ref(archive/'Import_Manifest_before.json'),
        'existing_import_role_and_source_binding_remain_valid':True,
        'presentation_hashes_supersede_old_page_hashes_only':True,'actual_human_confirmations_created':0,
        'generator':ref(ROOT/'tools/research_rq4_assisted_review.py'),'updater':ref(Path(__file__)),
        'criteria_or_experimental_outputs_changed':False})
    print('Updated HS/KQ pages; all1761assessments per page and source bindings unchanged. No human confirmation entered.')


if __name__=='__main__':update()
