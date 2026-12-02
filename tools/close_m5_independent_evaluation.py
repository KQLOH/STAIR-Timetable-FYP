"""Validate and score the actual returns for the previously sealed M5 outputs."""

import base64
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.analysis.grounded import validate_output
from backend.analysis.local_choice import feasible_slot_exists
from backend.reconstruction.models import digest
from tools.assess_m5_review_returns import LABELS, assess, attest
from tools.m5_simple_review.package_reviews import DESTINATION, ROLES, TRANSFER
from tools.prepare_m5_outstanding_reviews import OUT, PACK, PHASE3, PHASE4, ROOT as PACKAGE_ROOT, csv_rows, read, sha

PRIVATE = OUT / 'M5_Independent_Closure_20261202'
RAW = PRIVATE / 'Raw_Returns'
PUBLIC_FIELDS = PRIVATE / 'Release_Evidence'
BINDING = OUT / 'm5_review_binding.json'
AMENDMENT = ROOT / 'outputs/Chapter56_Experiment_Handover/Research_Final_Freeze_20261201/Prospective_Execution_v1/Confirmed_Amendment_Agreement.json'
GUESS_CONDITION = {'C1':'FACTS_ONLY', 'AI':'ANALYSIS_ASSISTANCE'}
ARM = {'C1':'C1', 'AI':'P1-A', 'D':'D (diagnostic)'}
REVIEWERS = {'CHECKER':'jy','R1':'wc','R2':'isaac'}
EXPECTED_DATE = '2026-12-02'
CRITICAL = {'critical_recommendation_window','occupied_interval','earliest_latest_observed'}


def bytes_sha(data):
    return hashlib.sha256(data).hexdigest()


def preserve(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f'EVIDENCE_ALREADY_EXISTS_WITH_DIFFERENT_BYTES: {path.name}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)


def json_record(path, obj):
    preserve(path, (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


def csv_record(path, rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    preserve(path, buf.getvalue().encode('utf-8'))


def parse_csv(data):
    with io.StringIO(data.decode('utf-8-sig'), newline='') as buf:
        reader = csv.DictReader(buf)
        return reader.fieldnames, list(reader)


def verify_outputs(role, binding, original, ui, key):
    if role == 'CHECKER':
        source = 'Source_Folios.pdf'
        assert bytes_sha(original.read(source)) == bytes_sha(ui.read(source)) == binding['source_folios_sha256']
        return
    _, assignments = parse_csv(original.read('Ratings.csv'))
    expected = binding['manifest']['raters'][role]
    rows = []
    for item in assignments:
        case, label, file = (item[k] for k in ('case_id','output_label','file'))
        assert file == f'Case_{case}_{label}.html'
        content_sha = bytes_sha(original.read(file))
        assert content_sha == bytes_sha(ui.read(file)) == key[case,label]['output_sha256']
        assert key[case,label]['condition'] in GUESS_CONDITION
        rows.append([case,label,content_sha])
    assert digest(rows) == expected['assignment_digest']


def intake(binding, key):
    submissions, validation, response_rows = {}, {}, {}
    identities = set()
    for role, (source_zip, ui_zip) in ROLES.items():
        is_checker = role == 'CHECKER'
        name = f'RQ4_{role}_Review_Return.zip'
        received = Path.home() / 'Downloads' / name
        raw_bytes = received.read_bytes()
        original_path = TRANSFER / (source_zip + '.zip')
        assert sha(original_path) == sha(PACK / original_path.name) == binding['zip_sha256'][role]
        ui_path = DESTINATION / ui_zip
        form = 'Claim_Checks.csv' if is_checker else 'Ratings.csv'
        expected_count = 517 if is_checker else 40
        expected_assignment = (binding['manifest']['checker_digest'] if is_checker
                               else binding['manifest']['raters'][role]['assignment_digest'])
        with ZipFile(original_path) as original, ZipFile(ui_path) as ui, ZipFile(io.BytesIO(raw_bytes)) as returned:
            assert original.testzip() is None and ui.testzip() is None and returned.testzip() is None
            assert set(returned.namelist()) == {'Role_Eligibility.csv',form} and len(returned.namelist()) == 2
            verify_outputs(role, binding, original, ui, key)
            headers, rows = parse_csv(returned.read(form))
            source_headers, assigned = parse_csv(original.read(form))
            assert headers == source_headers and len(rows) == len(assigned) == expected_count
            assert all(set(row) == set(headers) and all(row[k] and row[k].strip() for k in headers) for row in rows)
            fixed = ('review_unit_id','case_id','semantic_type','value') if is_checker else ('case_id','output_label','file')
            invariant = lambda row: tuple(row[k] for k in fixed)
            assert len({invariant(row) for row in rows}) == expected_count
            assert Counter(map(invariant,rows)) == Counter(map(invariant,assigned))
            if is_checker:
                assert all(r['actual_label'] in LABELS for r in rows)
            else:
                assert all(r['usefulness_1_to_5'] in ('1','2','3','4','5') and
                           r['guess_confidence_1_to_5'] in ('1','2','3','4','5') and
                           r['condition_guess'] in (*GUESS_CONDITION.values(),'UNSURE') for r in rows)
            eligibility_headers, records = parse_csv(returned.read('Role_Eligibility.csv'))
            orig_headers, expected_records = parse_csv(original.read('Role_Eligibility.csv'))
            record, = records
            expected_record, = expected_records
            assert eligibility_headers == orig_headers and all(record[k] and record[k].strip() for k in eligibility_headers)
            assert record['role'] == role == expected_record['role']
            assert record['assignment_digest'] == expected_record['assignment_digest'] == expected_assignment
            assert record['review_date_iso'] == EXPECTED_DATE and record['eligibility_statement_confirmed_yes'].casefold() == 'yes'
            target = RAW / role
            for member in (form,'Role_Eligibility.csv'):
                preserve(target / member, returned.read(member))
            preserve(RAW / name, raw_bytes)
            identity, day = attest(target,role,expected_assignment)
            assert identity == REVIEWERS[role] and identity not in identities
            identities.add(identity)
            submissions[role] = target
            response_rows[role] = rows
            validation[role] = {
                'role_attested':True,'stated_review_date':day.isoformat(),
                'owner_assigned_name_matches_actual_return':True, 'declared_role_eligibility_and_independence':True,
                'row_count':len(rows),'blank_required_fields':0,
                'received_archive_sha256':bytes_sha(raw_bytes),'archive_bytes':len(raw_bytes),
                'return_members_sha256':{member:sha(target / member) for member in (form,'Role_Eligibility.csv')},
                'original_outbound_archive_sha256':sha(original_path),'used_interface_archive_sha256':sha(ui_path),
                'frozen_assignment_digest_verified':True,
            }
    assert len(identities) == 3
    return submissions, validation, response_rows


def hist(values, categories):
    counts = Counter(values)
    return {str(value):counts[value] for value in categories}


def recognition(rows):
    decided = [row for row in rows if row['guess'] != 'UNSURE']
    correct = [row for row in decided if row['guess_correct'] == 1]
    wrong = [row for row in decided if row['guess_correct'] == 0]
    summarize = lambda rows: (float(np.mean([r['confidence'] for r in rows])) if rows else None)
    return {
        'outputs':len(rows),'correct':len(correct),'incorrect_decisive':len(wrong),'unsure':len(rows)-len(decided),
        'accuracy_all_outputs':len(correct)/len(rows),
        'accuracy_among_decisive_guesses':len(correct)/len(decided) if decided else None,
        'guess_counts':hist((r['guess'] for r in rows),('FACTS_ONLY','ANALYSIS_ASSISTANCE','UNSURE')),
        'confidence_histogram':hist((r['confidence'] for r in rows),range(1,6)),
        'mean_confidence':summarize(rows),'median_confidence':float(np.median([r['confidence'] for r in rows])),
        'mean_confidence_correct':summarize(correct),'mean_confidence_incorrect_decisive':summarize(wrong),
        'mean_confidence_unsure':summarize([r for r in rows if r['guess']=='UNSURE']),
    }


def usefulness(scored, case_refs):
    raw = []
    by_case = defaultdict(dict)
    for row in scored['raw_masked_rating_rows']:
        case = case_refs[row['case_id']]
        arm = ARM[row['condition']]
        rating = {
            'case':case,'condition':arm,'role':row['role'],'score':row['score'],'guess':row['guess'],
            'confidence':row['guess_confidence'],'guess_correct':('' if row['guess']=='UNSURE' else
                                                               int(row['guess']==GUESS_CONDITION[row['condition']])),
        }
        raw.append(rating)
        by_case[case][arm,row['role']] = row['score']
    cases = []
    paired = []
    arm_stats = {}
    for case, measurements in sorted(by_case.items()):
        item = {'case':case}
        for role in ('R1','R2'):
            c1, p1a = (measurements[arm,role] for arm in ('C1','P1-A'))
            paired.append({'case':case,'role':role,'C1':c1,'P1_A':p1a,'difference':p1a-c1})
            item[f'{role}_C1'] = c1
            item[f'{role}_P1_A'] = p1a
        item['C1_mean'] = (item['R1_C1']+item['R2_C1'])/2
        item['P1_A_mean'] = (item['R1_P1_A']+item['R2_P1_A'])/2
        item['paired_mean_difference'] = item['P1_A_mean']-item['C1_mean']
        cases.append(item)
    for arm, field in (('C1','C1_mean'),('P1-A','P1_A_mean')):
        scores = [r['score'] for r in raw if r['condition']==arm]
        means = [c[field] for c in cases]
        arm_stats[arm] = {
            'raw_count':len(scores),'raw_categories':hist(scores,range(1,6)),
            'raw_median':float(np.median(scores)),'median_schedule_mean':float(np.median(means)),
            'schedule_mean_distribution':{str(k):v for k,v in sorted(Counter(means).items())},
            'raw_categories_by_role':{
                role:hist((r['score'] for r in raw if r['condition']==arm and r['role']==role),range(1,6))
                for role in ('R1','R2')
            },
        }
    paired_values = [x['paired_mean_difference'] for x in cases]
    assert sorted(paired_values) == sorted(scored['schedule_differences'])
    assert arm_stats['P1-A']['median_schedule_mean'] == scored['absolute_AI_median']
    assert len(raw) == 80 and len(cases) == 20 and len(paired) == 40
    guesses = {
        'overall':recognition(raw),
        'by_role':{role:recognition([r for r in raw if r['role']==role]) for role in ('R1','R2')},
        'by_condition':{arm:recognition([r for r in raw if r['condition']==arm]) for arm in ('C1','P1-A')},
        'denominators':'Correct / all outputs includes UNSURE; decisive accuracy excludes UNSURE.',
    }
    return raw, cases, paired, {
        'arm_distributions':arm_stats,'paired_median_improvement':scored['paired_median'],
        'paired_bootstrap_95_interval':scored['CI95'],
        'bootstrap':{'replicates':10000,'unit':'paired schedules with both raters','rng':'PCG64',
                     'seed':scored['seed'],'percentile_method':'linear 2.5th and 97.5th percentiles'},
        'paired_schedule_difference_distribution':{str(k):v for k,v in sorted(Counter(paired_values).items())},
        'P1_A_gt_C1':scored['AI_gt_C1'],'P1_A_eq_C1':scored['AI_eq_C1'],'P1_A_lt_C1':scored['AI_lt_C1'],
        'agreement':{'linear_weighted_cohen_kappa':scored['weighted_kappa'],'exact_agreement':scored['raw_agreement'],
                     'matched_outputs':40,'categories':[1,2,3,4,5],
                     'contingency_R1_rows_R2_columns':scored['contingency']},
        'condition_recognition':guesses,
    }


def factuality(scored, judgments, case_refs):
    claims = {row['review_unit_id']:row for row in judgments}
    groups = defaultdict(set)
    for found in csv_rows(PHASE4 / 'Occurrence_Map.csv'):
        groups[found['case_id'], found['condition']].add(found['review_unit_id'])
    assert len(groups) == 60
    rows = []
    for item in scored['case_and_condition']:
        ids = groups[item['case_id'], item['condition']]
        types = [claims[identity]['semantic_type'].split(':')[0] for identity in ids]
        label_counts = Counter(claims[identity]['actual_label'] for identity in ids)
        assert label_counts == Counter(item['labels'])
        critical_total = sum(t in CRITICAL for t in types)
        rows.append({
            'case':case_refs[item['case_id']],'condition':ARM[item['condition']],
            'unique_units':item['unique_units'], 'supported':label_counts['SUPPORTED'],
            'contradicted':label_counts['CONTRADICTED'],'unverifiable':label_counts['UNVERIFIABLE'],
            'FC':item['FC'],'critical_units':critical_total,'critical_failures':len(item['critical_failures']),
        })
    primary = [r for r in rows if r['condition']=='P1-A']
    assert sum(r['FC']>=.95 for r in primary) == scored['AI_schedules_with_FC_at_least_095']
    assert sum(r['critical_failures'] for r in primary) == scored['AI_critical_failures']
    single = []
    for index, label in enumerate(judgments,1):
        single.append({'unit':f'U{index:04d}','case':case_refs[label['case_id']],
                       'semantic_type':label['semantic_type'].split(':')[0],
                       'judgment':label['actual_label'],
                       'recorded_entry_mode':'CASE_BATCH' if 'reviewer case batch' in label['adjudication'] else 'INDIVIDUAL'})
    report = {
        'counts_all_unique_units':dict(Counter(r['actual_label'] for r in judgments)),
        'mapped_occurrences':1474,'case_batch_labels':sum(r['recorded_entry_mode']=='CASE_BATCH' for r in single),
        'P1_A_schedules_meeting_FC_ge_095':sum(r['FC']>=.95 for r in primary),'schedule_count':len(primary),
        'P1_A_min_FC':min(r['FC'] for r in primary),
        'P1_A_critical_units_checked':sum(r['critical_units'] for r in primary),
        'P1_A_critical_failures':sum(r['critical_failures'] for r in primary),
        'P1_A_unique_units_summed_across_schedules':sum(r['unique_units'] for r in primary),
        'P1_A_supported_units_summed_across_schedules':sum(r['supported'] for r in primary),
    }
    return rows, single, report


def interval(row):
    return tuple(datetime.fromisoformat(row[k]) for k in ('start','end'))


def objective(binding, case_refs):
    cases = []
    for control in binding['exact_objective_precheck']:
        case = control['case']
        path = PHASE3 / 'cohort' / (case+'.json')
        assert sha(path) == control['phase3_output_sha256']
        record = read(path)
        payload = record['payload']
        assert digest(payload) == record['payload_digest']
        assert record['masked_id'] == case
        assert sha(ROOT / record['reference_binding']['path']) == record['reference_binding']['sha256']
        assert control['body_bound_to_source_sha256'] == binding['source_file_sha256']
        output = record['model']
        raw = {'claims':[{k:r[k] for k in ('fact_id','value')} for r in output['claims']],
               'recommendations':[{k:r[k] for k in ('window_id','activity')} for r in output['recommendations']],
               'no_window':output['no_window']}
        assert validate_output(raw,payload) == output
        recommendations = output['recommendations']
        assert len(recommendations) == control['validated_actionable_windows']
        buffer = timedelta(minutes=payload['buffer_minutes'])
        taken = list(map(interval,payload['busy_intervals']))
        delivered = list(map(interval,recommendations))
        bad = sum(any(max(s,a-buffer)<min(e,b+buffer) for a,b in taken) or
                  any(max(s,a)<min(e,b) for j,(a,b) in enumerate(delivered) if j!=i)
                  for i,(s,e) in enumerate(delivered))
        feasible = feasible_slot_exists(payload)
        assert feasible == control['feasible']
        cases.append({'case':case_refs[case], 'feasible':feasible, 'delivered_valid':len(recommendations)-bad,
                      'delivered':len(delivered), 'overlapping_windows':bad,
                      'valid_no_window_response':output['no_window'] and not delivered,
                      'C1_recommendations':len(record['C1']['recommendations'])})
    count = len(cases)
    feasible = sum(c['feasible'] for c in cases)
    n_nw = count-feasible
    n_vr = sum(c['feasible'] and bool(c['delivered_valid']) for c in cases)
    n_ovr = sum(c['overlapping_windows'] for c in cases)
    n_windows = sum(c['delivered'] for c in cases)
    return sorted(cases,key=lambda c:c['case']), {
        'schedules':count,'feasible_schedules':feasible,'valid_delivery_schedules':n_vr,
        'CRC':n_vr/feasible if feasible else None,
        'OVR_numerator':n_ovr,'OVR_denominator':n_windows,'OVR':n_ovr/n_windows if n_windows else None,
        'natural_no_window_schedules':n_nw,
        'natural_no_window_correctness':sum(not c['feasible'] and c['valid_no_window_response'] for c in cases)/n_nw if n_nw else None,
        'C1_delivered_recommendations':sum(c['C1_recommendations'] for c in cases),
        'validation_scope':'Recorded, hash-bound exact outputs, frozen policy and payloads. No regeneration.',
    }


def encrypt_originals(validation):
    # The published envelope carries only authenticated ciphertext. The key
    # and exact original containers are kept in the separate private directory.
    key_path = PRIVATE / 'M5_Raw_Returns_AES256_Key.bin'
    if not key_path.is_file():
        preserve(key_path, AESGCM.generate_key(bit_length=256))
    secret = key_path.read_bytes()
    inner = io.BytesIO()
    with ZipFile(inner,'w',compression=ZIP_DEFLATED) as z:
        for role in ROLES:
            name = f'RQ4_{role}_Review_Return.zip'
            data = (RAW/name).read_bytes()
            assert bytes_sha(data) == validation[role]['received_archive_sha256']
            # with a stable timestamp, the payload is deterministic on review
            z.writestr(ZipInfo(name),data)
    payload = inner.getvalue()
    path = PUBLIC_FIELDS/'Raw_Review_Returns_Encrypted.json'
    tag = b'STAIR-Timetable/M5/independent-return-originals/v1'
    binary = lambda data: base64.b64encode(data).decode('ascii')
    crypto = AESGCM(secret)
    if path.exists():
        envelope = read(path)
        restored = crypto.decrypt(base64.b64decode(envelope['nonce_base64']),
                                  base64.b64decode(envelope['ciphertext_and_tag_base64']),tag)
        assert restored == payload
    else:
        nonce = os.urandom(12)
        protected = crypto.encrypt(nonce,payload,tag)
        restored = crypto.decrypt(nonce,protected,tag)
        assert restored == payload
        json_record(path,{
            'format':'AES-256-GCM authenticated encrypted ZIP','aad_utf8':tag.decode('ascii'),
            'nonce_base64':binary(nonce),'ciphertext_and_tag_base64':binary(protected),
            'plaintext_zip_sha256':bytes_sha(payload),
            'original_zip_hashes':{r:v['received_archive_sha256'] for r,v in validation.items()},
            'key_custody':'Separate researcher-only file under the private closure directory. The key is excluded from this handover.',
        })
    with ZipFile(io.BytesIO(restored)) as z:
        assert z.testzip() is None
        for role in ROLES:
            suffix = f'RQ4_{role}_Review_Return.zip'
            assert bytes_sha(z.read(suffix)) == validation[role]['received_archive_sha256']


def main():
    assert ROOT == PACKAGE_ROOT
    binding = read(BINDING)
    assert sha(AMENDMENT) == binding['release_authority_sha256']
    mask = {(row['masked_id'],row['label']):row for row in csv_rows(PHASE3 / 'condition_key_researcher_only.csv')}
    returns, validation, response_rows = intake(binding,mask)
    scored = assess(returns)
    assert scored['claims']['status'] == 'COMPLETE_ACTUAL_CHECKER_LABELS'
    assert scored['ratings']['status'] == 'COMPLETE_ACTUAL_NUMERIC_RATINGS_ONLY_NOT_FULL_H4'
    masked_cases = [row['case'] for row in binding['exact_objective_precheck']]
    reference = {case:f'S{index:02d}' for index,case in enumerate(
        sorted(masked_cases,key=lambda c:bytes_sha(f'M5 closed public case {c}'.encode())),1)}
    scores, schedule_scores, rater_differences, human = usefulness(scored['ratings'],reference)
    case_claims, individual_claims, facts = factuality(scored['claims'],response_rows['CHECKER'],reference)
    case_delivery, delivery = objective(binding,reference)
    assert delivery['schedules'] == 20
    assert delivery['feasible_schedules'] == scored['machine']['feasible']
    assert delivery['valid_delivery_schedules'] == scored['machine']['validated_recommendation_schedules']
    registered = read(ROOT/'outputs/Research_Evidence_Handover/03_Registered_Spring/R005/generation_results.json')
    factuality_pass = facts['P1_A_schedules_meeting_FC_ge_095']>=18
    absolute_pass = human['arm_distributions']['P1-A']['median_schedule_mean']>=4
    paired_pass = human['paired_median_improvement']>=1
    criteria = {
        'H4.0':'PASS_EXACT_AUTHORISED_M5_FRAME','H4.1':'PASS' if factuality_pass else 'FAIL',
        'H4.2':'PASS' if facts['P1_A_critical_failures']==0 else 'FAIL',
        'H4.3':'N/A' if delivery['OVR'] is None else 'PASS' if delivery['OVR']==0 else 'FAIL',
        'H4.4':'N/A' if delivery['CRC'] is None else 'PASS' if delivery['CRC']>=.8 else 'FAIL',
        'H4.5':'N/A' if delivery['natural_no_window_correctness'] is None else
                'PASS' if delivery['natural_no_window_correctness']==1 else 'FAIL',
        'H4.6':'PASS' if absolute_pass else 'FAIL','H4.7':'PASS' if paired_pass else 'FAIL',
        'RO4.1':'PASS_DOCUMENTED_DISTINCT_ROLE_ATTESTATIONS',
    }
    results = {
        'scope':'AUTHORISED_EXACT_20_OUTPUT_M5_INDEPENDENT_HUMAN_EVALUATION_POST_EXPOSURE',
        'new_R005_release':False,'new_predictions':0,'actual_return_counts':{'checker':517,'R1':40,'R2':40,'role_declarations':3},
        'factuality':facts,'delivery':delivery,'usefulness':human,
        'original_R005':{k:registered[k] for k in ('facts_only_fallbacks','failures','CRC','OVR','no_window_reference_schedules',
                                                   'actual_independent_claim_reviews','actual_usefulness_ratings','H4_status')},
        'Table_3_8_M5_criteria':criteria,
        'H4_applicable_joint_gate_pass':all(criteria[k]=='PASS' for k in
                                         ('H4.1','H4.2','H4.3','H4.4','H4.6','H4.7')),
        'full_H4_assessability':all(value!='N/A' for value in criteria.values()),
        'output_scope_limit':'Already exposed, post-R005 exact outputs on originally frozen source cases. The reviews are new human evidence for those outputs.',
    }
    json_record(PRIVATE/'Full_Restricted_Scoring_Record.json',scored)
    json_record(PUBLIC_FIELDS/'M5_Return_Validation.json',{
        'scope':binding['scope'],'actual_returns':validation,'distinct_roles':len(validation),
        'frozen_binding_sha256':sha(BINDING),'amendment_authority_sha256':sha(AMENDMENT),
        'sealed_scoring_bindings_verified':True,'private_mask_used':True,
        'eligibility_basis':'Recorded reviewer declarations with the owner-assigned identities; no independent identity audit claimed.',
        'without_regeneration':True,'ordinal_score_and_condition_fields_verified':True,
    })
    json_record(PUBLIC_FIELDS/'M5_Independent_Evaluation_Results.json',results)
    for name,rows in (
        ('M5_Masked_Paired_Ratings.csv',sorted(scores,key=lambda r:(r['case'],r['condition'],r['role']))),
        ('M5_Schedule_Usefulness.csv',schedule_scores),('M5_Rater_Paired_Differences.csv',rater_differences),
        ('M5_Factuality_By_Schedule.csv',sorted(case_claims,key=lambda r:(r['case'],r['condition']))),
        ('M5_Claim_Decisions.csv',individual_claims),('M5_Controlled_Delivery_By_Schedule.csv',case_delivery),
    ):
        csv_record(PUBLIC_FIELDS/name,rows)
    encrypt_originals(validation)
    print(json.dumps({'claims':facts,'delivery':delivery,'usefulness':human,'H4_criteria':criteria},indent=2))


if __name__ == '__main__':
    main()
