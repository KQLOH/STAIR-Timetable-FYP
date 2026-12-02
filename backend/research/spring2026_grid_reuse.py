"""Exact PRE-02 reuse for an invariant, completely blocked stacked development frame."""

from hashlib import sha256
import json
import re
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from backend.reconstruction.constraints import feasible, timetable_findings
from backend.reconstruction.decoder import Budget, _options, components
from backend.reconstruction.models import canonical_bytes, digest
from backend.research.spring2026_execution import decode_page, grid_entry, run_configuration, graph_for_frame
from backend.research.spring2026_pre02 import assemble_candidate, documented_axes, score_final_states
from backend.review.selection import DevelopmentInput, result_from_development_vector, select_development
from backend.review.registration import RuntimeFeatures, routing_score


def invariant_choices(frames, settings, axes):
    matrix = np.asarray(axes, dtype=np.int64)
    for frame in frames:
        graph = graph_for_frame(frame, settings) if frame.get('sealed_stacked_graph') is not None else None
        # Source applicability is applied only after decode_page has selected
        # assignments. It cannot change the candidate-option proof below.
        if graph is None:
            return False
        started = monotonic()
        for groups in components(graph):
            if len(groups) != 1:
                return False
            group, = groups
            budget = Budget(settings, monotonic, started)
            vectors = []
            for selected, record, findings, _ in _options(group, graph, settings, budget):
                assignments = [(group, selected)] if selected is not None else []
                findings = findings + timetable_findings(assignments, graph)
                budget.charge(assignments=1, operations=len(findings)+sum(len(rows) for _, rows in assignments))
                if not feasible(findings, 'constrained'):
                    vectors.append(np.full(len(axes), -10**9))
                    continue
                base = [record['components'].get(name, 0) for name in ('extraction','relations','completeness')]
                penalties = [record['soft_magnitudes'][name] for name in ('P01','P02')]
                # Exact half-even fixed point, including ties, matches the decoder.
                def rounded(values):
                    q, r = np.divmod(values, 10000)
                    return q + ((r > 5000) | ((r == 5000) & (q % 2 == 1)))
                vectors.append(rounded(matrix[:,:3] @ base) - matrix[:,3]*record['missing_expected_fields']
                               - rounded(matrix[:,4:6] @ penalties))
            choices = np.argmax(vectors, axis=0)
            if np.any(choices != choices[0]):
                return False
    return True


def exact_active_grid(*,out,frames,oracle,oracle_digest,policy,references,evaluate,
                      mandatory,conditional,fields,page_scope,reference_digest,report,save):
    """Exact reuse for an invariant, empty-calendar, non-conflicting CREATE frame.

    Candidate choices are proved across every registered tuple. Full production
    replay checks the score/revision/calendar algebra at three boundary tuples.
    All 83,160 operating points are then evaluated using the registered selector.
    No reference value supplies a prediction or changes a routing decision.
    """
    from copy import deepcopy
    from backend.review.selection import TAU_GRID
    axes=sorted(documented_axes());settings,first=grid_entry(axes[0],policy)
    if any(oracle['initial_snapshots'].values()) or not invariant_choices(frames,settings,axes):
        return None
    baseline=run_configuration(frames,oracle,settings,first,fields,oracle_digest)
    if baseline['failures'] or any(r['score'] is not None and r.get('feature_indices') is None
                                   for r in baseline['routing_rows']):return None
    expected={r['row_id']:r for r in oracle['rows']}
    if any(r['observed_entries']!=expected[r['row_id']]['expected_entries']
           for capture in baseline['observed_calendar_by_tau'] for r in capture['rows']):return None
    templates={};row_for_candidate={};by_stable={r['stable_key']:r['row_id'] for r in oracle['rows'] if r['stable_key']}
    for frame in frames:
        decoded=decode_page(frame,settings,first,fields)
        for event in decoded['events']:
            row=by_stable.get(event.identity.stable_key)
            if row is None or row in row_for_candidate.values():return None
            row_for_candidate[event.candidate_id]=row
            templates[event.candidate_id]=(canonical_bytes(event.revision.model_dump(mode='json')),
                                          str(event.revision.revision_id).encode('ascii'))
    if set(templates)!={r['ledger_id'] for r in baseline['routing_rows']}:return None
    def revisions(config):
        result={}
        for key,(body,revision) in templates.items():
            parsed=json.loads(body)
            parsed['configuration_digest']=config.settings_digest
            parsed.pop('revision_id')
            parsed['revision_id']=str(uuid5(NAMESPACE_URL,'source-bound-revision-v2:'+digest(parsed)))
            result[key]=digest(parsed)
        return result
    bases={r['ledger_id']:None if r.get('feature_indices') is None else RuntimeFeatures(
        revision_digest='0'*64,**r['feature_indices']) for r in baseline['routing_rows']}
    def scores(config):
        return {key:None if basis is None else float(routing_score(basis,config.weights,config.penalty_weight))
                for key,basis in bases.items()}
    by_id={r['ledger_id']:r for r in baseline['routing_rows']}
    def accepted(ranked,tau):
        return {key for key,row in by_id.items() if row['gate_passed'] and not row['unresolved_soft_issue']
                and ranked[key] is not None and ranked[key]>=tau}
    # Empty initial snapshots and unique stable identities make CREATE-only
    # reconciliation separable. Subsets of this conflict-free full CREATE set
    # cannot introduce a collision or overwrite another row.
    for capture in baseline['observed_calendar_by_tau']:
        n=len(accepted({k:r['score'] for k,r in by_id.items()},capture['tau']))
        if capture['operations']!={k:v for k,v in {'CREATE':n,'BLOCKED':len(by_id)-n}.items() if v}:return None
    def calendar(ranked):
        captures=[]
        for template in baseline['observed_calendar_by_tau']:
            ids=accepted(ranked,template['tau']);active={row_for_candidate[k] for k in ids}
            rows=[{**r,'observed_entries':r['observed_entries'] if r['row_id'] in active else {}}
                  for r in template['rows']]
            operations={k:v for k,v in {'CREATE':len(ids),'BLOCKED':len(by_id)-len(ids)}.items() if v}
            captures.append({**template,'rows':rows,'operations':operations})
        return captures
    checks=[]
    for index in (0,len(axes)//2,len(axes)-1):
        cfg_settings,cfg=grid_entry(axes[index],policy);ranked=scores(cfg);rev=revisions(cfg)
        restored={**baseline,'routing_rows':[{**r,'score':ranked[r['ledger_id']],
                    'revision_digest':rev[r['ledger_id']]} for r in baseline['routing_rows']],
                    'observed_calendar_by_tau':calendar(ranked)}
        actual=baseline if index==0 else run_configuration(frames,oracle,cfg_settings,cfg,fields,oracle_digest)
        if restored!=actual:raise ValueError('Active grid algebra differs from complete production replay')
        checks.append({'configuration':cfg.checksum(),'raw_digest':digest(actual)})
    states=score_final_states(oracle,baseline['observed_calendar_by_tau'],oracle_digest)
    candidate,metrics=assemble_candidate(first,page_scope=page_scope,reference_digest=reference_digest,
        predictions=baseline['predictions'],references=references,routing_rows=baseline['routing_rows'],
        final_state_by_tau=states,oracle_digest=oracle_digest,evaluate=evaluate,mandatory=mandatory,
        conditional=conditional,calendar_row_scope={r['row_id']:r['page_id'] for r in oracle['rows']})
    pre01_digest=digest(report.model_dump(mode='json'))
    unit=DevelopmentInput(origin='AUTHENTIC',partition='development',pre01_artifact_digest=pre01_digest,candidates=(candidate,))
    out.mkdir();save(out/'shared_raw_execution.json',baseline)
    save(out/'exact_reuse_proof.json',{'registered_candidate_choice_proofs':len(axes),'production_replays':checks,
        'empty_initial_calendar':True,'unique_stable_identities':True,'full_create_set_conflict_free':True,
        'scores_and_revisions_recomputed':True,'calendar_subsets_recomputed':True,'selector':'registered select_development',
        'post_decode_authority_does_not_change_option_selection':True,'heldout_pages':0})
    vector=[];input_hash=sha256();seen=set();calendar_flags_cache={};point_vectors={}
    # Cache repeated row serialization only; scores, exact revision identities,
    # threshold membership and all selector feasibility checks remain explicit.
    static_rows={r.ledger_id:canonical_bytes(r.model_dump(mode='json')).rstrip(b'\n')
                 for r in candidate.rows if not r.predicted and not r.ledger_id.startswith('calendar:calendar:')}
    with (out/'development_input.json').open('xb') as handle:
        def emit(blob):input_hash.update(blob);handle.write(blob)
        emit(b'{"candidates":[')
        for index,axis in enumerate(axes):
            _,config=grid_entry(axis,policy);ranked=scores(config);rev=revisions(config)
            if config.checksum() in seen:raise ValueError('Duplicate registered configuration')
            seen.add(config.checksum())
            active=[{row_for_candidate[k] for k in accepted(ranked,tau)} for tau in TAU_GRID]
            rows=[];serialized=[]
            for row in candidate.rows:
                if row.predicted:
                    updated=row.model_copy(update={'score':ranked[row.ledger_id],'revision_digest':rev[row.ledger_id]})
                    packed=canonical_bytes(updated.model_dump(mode='json')).rstrip(b'\n')
                elif row.ledger_id.startswith('calendar:calendar:'):
                    row_id=row.ledger_id.removeprefix('calendar:')
                    flags=tuple(expected[row_id]['target']=='EVENT' and row_id not in ids for ids in active)
                    updated=row.model_copy(update={'harmful_final_state_by_tau':flags})
                    key=(row.ledger_id,flags)
                    if key not in calendar_flags_cache:calendar_flags_cache[key]=canonical_bytes(updated.model_dump(mode='json')).rstrip(b'\n')
                    packed=calendar_flags_cache[key]
                else:updated=row;packed=static_rows[row.ledger_id]
                rows.append(updated);serialized.append(packed)
            current=candidate.model_copy(update={'configuration':config,'rows':tuple(rows)})
            # Revisions/configuration identities are not inputs to threshold
            # feasibility. Equal full score vectors, under the proven fixed
            # gates/matches/calendar mapping, have exactly equal point metrics.
            # Preserve each registered configuration and its own row ledger.
            score_key=tuple(ranked[key] for key in templates)
            if score_key not in point_vectors:
                point_vectors[score_key]=select_development(unit.model_copy(update={'candidates':(current,)}))['candidate_vector'][0]
            evaluated={**point_vectors[score_key],'configuration_digest':config.checksum(),
                       'pipeline_digest':config.pipeline_digest(),'parameter_tuple':list(config.parameter_tuple())}
            vector.append(evaluated)
            if index:emit(b',')
            emit(b'{"configuration":'+canonical_bytes(config.model_dump(mode='json')).rstrip(b'\n')
                 +b',"reference_count":'+str(current.reference_count).encode('ascii')+b',"rows":['+b','.join(serialized)+b']}')
            if index==0 or (index+1)%250==0 or index+1==len(axes):
                print(f'{index+1}/{len(axes)} registered configurations; {(index+1)*len(TAU_GRID)} threshold points',flush=True)
            if (index+1)%1000==0:
                handle.flush()
                save(out/f'evaluated_vector_{index+1:04d}.json',vector[-1000:])
        emit(b'],"origin":"AUTHENTIC","partition":"development","pre01_artifact_digest":"'+pre01_digest.encode('ascii')+b'"}\n')
    selection=result_from_development_vector(vector,'AUTHENTIC',pre01_digest,input_hash.hexdigest())
    save(out/'pre02_selection.json',selection)
    save(out/'configuration_evaluation.json',{'configurations':len(vector),'threshold_points':len(vector)*len(TAU_GRID),
        'shared_evaluation':metrics['exact_event'],'shared_field_metrics':metrics['field_metrics'],
        'oracle_rows_per_threshold':len(oracle['rows']),'full_replays_compared':checks,
        'distinct_exact_routing_score_vectors':len(point_vectors)})
    return selection['status']


def exact_invariant_grid(*, out, frames, oracle, oracle_digest, policy, references, evaluate,
                         mandatory, conditional, fields, page_scope, reference_digest, report, save):
    axes = sorted(documented_axes())
    settings, first = grid_entry(axes[0], policy)
    if not invariant_choices(frames, settings, axes):
        return None
    baseline = run_configuration(frames, oracle, settings, first, fields, oracle_digest)
    if baseline['failures'] or any(
        (row['gate_passed'] and not row['unresolved_soft_issue']) or row['review_eligible']
        or (row['score'] is not None and row.get('feature_indices') is None)
        for row in baseline['routing_rows']
    ):
        return exact_active_grid(out=out,frames=frames,oracle=oracle,oracle_digest=oracle_digest,
            policy=policy,references=references,evaluate=evaluate,mandatory=mandatory,conditional=conditional,
            fields=fields,page_scope=page_scope,reference_digest=reference_digest,report=report,save=save)
    templates = {}
    for frame in frames:
        decoded = decode_page(frame, settings, first, fields)
        for event in decoded['events']:
            payload = canonical_bytes(event.revision.model_dump(mode='json'))
            templates[event.candidate_id] = (payload, str(event.revision.revision_id).encode('ascii'))
    if set(templates) != {row['ledger_id'] for row in baseline['routing_rows']}:
        return None

    def revisions(config):
        result = {}
        for key, (payload, revision) in templates.items():
            replacement = str(uuid5(NAMESPACE_URL, 'm4-revision:'+key+'constrained'+config.settings_digest))
            body = payload.replace(revision,replacement.encode('ascii'),1).replace(
                first.settings_digest.encode('ascii'),config.settings_digest.encode('ascii'),1)
            result[key] = sha256(body).hexdigest()
        return result

    def basis_key(data):
        return None if data is None else tuple(data[name] for name in ('x','r','c','penalty'))

    by_id = {row['ledger_id']:basis_key(row.get('feature_indices')) for row in baseline['routing_rows']}
    bases = {key:RuntimeFeatures(revision_digest='0'*64,x=key[0],r=key[1],c=key[2],penalty=key[3])
             for key in set(by_id.values()) if key is not None}

    def scores(config):
        weighted = {key:routing_score(basis,config.weights,config.penalty_weight) for key,basis in bases.items()}
        return {key:float(weighted[basis]) if weighted.get(basis) is not None else None for key,basis in by_id.items()}

    full_replay_configs = []
    for i in (0, len(axes)//2, len(axes)-1):
        config_settings, config = grid_entry(axes[i],policy)
        real = baseline if i == 0 else run_configuration(frames,oracle,config_settings,config,fields,oracle_digest)
        new_revisions = revisions(config)
        new_scores = scores(config)
        restored = {**baseline, 'routing_rows': [
            {**row,'revision_digest':new_revisions[row['ledger_id']],'score':new_scores[row['ledger_id']]}
            for row in baseline['routing_rows']]}
        if restored != real:
            raise ValueError('Grid algebra differs from the full registered runner replay')
        full_replay_configs.append(config.checksum())

    final_states = score_final_states(oracle, baseline['observed_calendar_by_tau'], oracle_digest)
    candidate, metrics = assemble_candidate(first, page_scope=page_scope, reference_digest=reference_digest,
        predictions=baseline['predictions'], references=references, routing_rows=baseline['routing_rows'],
        final_state_by_tau=final_states, oracle_digest=oracle_digest, evaluate=evaluate, mandatory=mandatory,
        conditional=conditional, calendar_row_scope={row['row_id']:row['page_id'] for row in oracle['rows']})
    pre01_digest = digest(report.model_dump(mode='json'))
    unit = DevelopmentInput(origin='AUTHENTIC',partition='development',pre01_artifact_digest=pre01_digest,candidates=(candidate,))
    template = select_development(unit)['candidate_vector'][0]
    if template['feasible']:
        return None
    out.mkdir()
    save(out/'shared_raw_execution.json',baseline)
    save(out/'exact_reuse_proof.json', {'eligible_option_selection_same_for_all':len(axes),'full_replays_compared':full_replay_configs,
        'shared_routing_gate_passes':sum(row['gate_passed'] for row in baseline['routing_rows']),
        'explicit_accept_requirements_block_all_rows':True,'calendar_and_extraction_results_reused':True,
        'routing_scores_recomputed_per_configuration':bool(bases),
        'revision_digests_recomputed_per_configuration':True,'heldout_pages':0})
    original_revisions = {row.ledger_id:row.revision_digest.encode('ascii') for row in candidate.rows if row.predicted}
    packed_rows = canonical_bytes([row.model_dump(mode='json') for row in candidate.rows]).rstrip(b'\n')
    index_by_digest = {value:key for key,value in original_revisions.items()}
    if len(index_by_digest) != len(original_revisions):
        raise ValueError('Configuration-dependent revision digests are not unique')
    token_pattern = re.compile(b'(?:"revision_digest":"('
        + b'|'.join(re.escape(value) for value in index_by_digest)
        + b')","score":(?:null|[0-9.eE+-]+))')
    pieces = token_pattern.split(packed_rows)
    slots = [index_by_digest[value] for value in pieces[1::2]]
    pieces = pieces[::2]
    if len(slots)!=len(original_revisions) or set(slots)!=original_revisions.keys():
        raise ValueError('Revision template must bind each prediction exactly once')
    vector = []
    input_hash = sha256()
    with (out/'development_input.json').open('xb') as handle:
        def output(blob):
            input_hash.update(blob)
            handle.write(blob)
        output(b'{"candidates":[')
        configurations = set()
        for i, axis in enumerate(axes):
            _, config = grid_entry(axis,policy)
            checksum = config.checksum()
            if checksum in configurations:
                raise ValueError('Duplicate D5 configuration')
            configurations.add(checksum)
            changes = revisions(config)
            ranked = scores(config)
            payloads = (b'"revision_digest":"'+changes[k].encode('ascii')+b'","score":'
                        +json.dumps(ranked[k],allow_nan=False).encode('ascii') for k in slots)
            packed = b''.join(chunk for pair in zip(pieces[:-1],payloads,strict=True)
                             for chunk in pair) + pieces[-1]
            if i:
                output(b',')
            output(b'{"configuration":'+canonical_bytes(config.model_dump(mode='json')).rstrip(b'\n')
                   +b',"reference_count":'+str(candidate.reference_count).encode('ascii')+b',"rows":'+packed+b'}')
            vector.append({**template,'configuration_digest':checksum,'pipeline_digest':config.pipeline_digest(),
                           'parameter_tuple':list(config.parameter_tuple())})
            if i==0 or (i+1)%500==0 or i+1==len(axes):
                print(f'{i+1}/{len(axes)} configurations evaluated using proven exact reuse',flush=True)
        output(b'],"origin":"AUTHENTIC","partition":"development","pre01_artifact_digest":"'
               +pre01_digest.encode('ascii')+b'"}\n')
    selection=result_from_development_vector(vector,'AUTHENTIC',pre01_digest,input_hash.hexdigest())
    save(out/'pre02_selection.json',selection)
    save(out/'configuration_evaluation.json', {'configurations':len(vector),'shared_evaluation':metrics['exact_event'],
                   'shared_field_metrics':metrics['field_metrics'],'shared_failure_pages':[],
                   'oracle_rows_per_threshold':len(oracle['rows']),'full_replays_compared':full_replay_configs})
    return selection['status']
