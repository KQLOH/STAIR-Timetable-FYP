"""Build an evidence-bounded HTML technical report and reproducible source bundle."""
from collections import Counter
import difflib
from html import escape
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ch56_experiments import OUT, load, save, sha, csv_file


def replace_json(path,value):
    # Only this runner's derived reports are replaceable. Raw experiments use x.
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def table(rows, keys):
    return '<table><thead><tr>'+''.join('<th>'+escape(k)+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join('<td>'+escape(str(row.get(k,'')))+'</td>' for k in keys)+'</tr>' for row in rows)+'</tbody></table>'


def main():
    import numpy as np
    extraction=load(OUT/'extraction/metrics.json');rq4=load(OUT/'rq4/metrics.json')
    baselines=load(OUT/'baselines/metrics.json');calendar=load(OUT/'calendar_final/metrics.json')
    boundary=load(OUT/'data_boundary.json')
    # Exploratory paired page resampling; this is not a confirmatory interval.
    import csv
    with (OUT/'extraction/per_page.csv').open(encoding='utf-8') as stream:page_rows=list(csv.DictReader(stream))
    conditions={v:[r for r in page_rows if r['variant']==v and r['method']=='P1' and r['target']=='strict_title_proxy']
        for v in ['v3_reproduced','v4']}
    assert [r['page'] for r in conditions['v3_reproduced']]==[r['page'] for r in conditions['v4']]
    rng=np.random.Generator(np.random.PCG64(20260905));draws=rng.integers(0,20,(10000,20))
    np.save(OUT/'extraction/exploratory_page_resample_indices.npy',draws,allow_pickle=False)
    replicates={}
    for variant,rows in conditions.items():
        values=np.array([[int(r[k]) for k in ['tp','fp','fn']] for r in rows])
        t,p,n=values[draws].sum(axis=1).T;replicates[variant]=2*t/(2*t+p+n)
    delta=replicates['v4']-replicates['v3_reproduced']
    replace_json(OUT/'extraction/uncertainty.json',{'metric':'strict native title proxy F1 delta V4 minus V3',
        'observed_delta':10/217,'percentile_interval_95':np.quantile(delta,[.025,.975]).tolist(),
        'resamples':10000,'seed':20260905,'resampling_unit':'page',
        'limitation':'Exploratory only; development reuse and shared source/cohort/course dependencies prevent confirmatory interpretation.'})
    # Preserve the historical C1 text and render advice from validated IDs only.
    outputs=[]
    for condition in ['baseline_prompt','ranked_prompt']:
        for i in range(1,21):
            r=load(OUT/f'rq4/{condition}/L26-{i:02d}.json')
            before=load(OUT/f'historical/Chapter56_Local_RQ4_20261128/L26-{i:02d}.json')
            c1=before['C1'];result=c1;decision=r['delivered']
            if decision['window']:
                day,start,end=r['options'][decision['window']]
                activity={'revision':'Review lecture notes and write recall questions.',
                    'practice':'Work through practice problems and review mistakes.',
                    'project':'Work on one clearly scoped project task.'}[decision['action']]
                result+=f' Suggested study block: {("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday")[day]} {start//60:02d}:{start%60:02d}-{end//60:02d}:{end%60:02d}. '+activity
            elif decision['status']=='DETERMINISTIC_NO_WINDOW':result+=' No window meets the fixed demonstration policy.'
            outputs.append({'id':r['id'],'page':r['page'],'condition':condition,'C1':c1,'delivered':result,
                'facts_preserved':result.startswith(c1),'reference_status':'NATIVE_STRUCTURAL_PROXY_NOT_INDEPENDENT_GOLD',
                'note':'Locally templated wording; fact preservation is not an independent human factuality rating.'})
    replace_json(OUT/'rq4/delivered_outputs.json',outputs)
    extra={'raw_preference_rate_before':6/20,'raw_preference_rate_ranked':14/20,
        'guarded_preference_rate':1.0,'guarded_opportunity_coverage':1.0,
        'delivered_buffer_violation_rate':0.0,'no_window_accuracy_in_real20':None,
        'no_window_denominator_in_real20':0,'stress_no_window_accuracy':rq4['stress_guarded_correct_abstentions']/rq4['stress_no_window_cases'],
        'validator_negative_rejection_rate':rq4['validator_true_rejections']/rq4['validator_invalid_probes'],
        'validator_valid_false_rejection_rate':rq4['validator_false_rejections']/rq4['validator_valid_controls'],
        'templated_fact_preservation':sum(r['facts_preserved'] for r in outputs),
        'templated_fact_preservation_denominator':len(outputs),'human_factuality_usefulness':'NOT_COLLECTED',
        'historical_no_window_0_of_2':'User-reported; exact raw two-case package not identified. New 4-case stress frame is different and not a paired improvement claim.'}
    replace_json(OUT/'rq4/additional_metrics.json',extra)
    # Compare failure identities, not merely counts, between source versions.
    test_summaries=[]
    for path in sorted((OUT/'tests').glob('*/summary.json')):test_summaries.append(load(path))
    comparisons=[]
    for label in ['sandbox','host','host_final']:
        runs={r['condition']:r for r in test_summaries if r['label']==label}
        if label=='host_final':
            runs.update({r['condition']:r for r in test_summaries if r['label']=='host' and r['condition']=='baseline'})
        if set(runs)=={'baseline','current'}:
            old={(f['type'],f['test']) for f in runs['baseline']['failures']}
            new={(f['type'],f['test']) for f in runs['current']['failures']}
            comparisons.append({'environment':label,'new_failure_identities':sorted(new-old),
                'resolved_failure_identities':sorted(old-new),'baseline_tests':runs['baseline']['tests_run'],
                'current_tests':runs['current']['tests_run']})
    replace_json(OUT/'tests/comparison.json',comparisons)
    tracked=set(subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines())
    changed=subprocess.check_output(['git','diff','--name-only','HEAD'],cwd=ROOT,text=True).splitlines()
    changed+=subprocess.check_output(['git','ls-files','--others','--exclude-standard'],cwd=ROOT,text=True).splitlines()
    changed=sorted(p for p in set(changed) if not p.startswith('outputs/'))
    source_records=[];patch=[]
    for rel in changed:
        source=ROOT/rel
        if not source.is_file():continue
        dest=OUT/'code_changes/source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
        before=subprocess.check_output(['git','show','HEAD:'+rel],cwd=ROOT) if rel in tracked else b''
        text=source.read_text(encoding='utf-8')
        patch.append('diff --git a/'+rel+' b/'+rel+'\n')
        if rel not in tracked:patch.append('new file mode 100644\n')
        patch.extend(difflib.unified_diff(before.decode('utf-8').splitlines(keepends=True),text.splitlines(keepends=True),
            fromfile='a/'+rel if rel in tracked else '/dev/null',tofile='b/'+rel))
        if rel.startswith('backend/layout/'):
            reason='Port reviewed opt-in source-clock axis; default ruled profile remains unchanged.'
        elif 'stacked_grid' in rel:
            reason='Bounded stacked-axis OCR, chroma masking, crop margins, word ownership and traceable evidence.'
        elif 'preference' in rel:
            reason='Union workload, explicit feasibility, deterministic priority, selective abstention and strict output checks.'
        elif rel=='backend/analysis/grounded.py':
            reason='Operational deterministic no-window short circuit and independent allowlist geometry checks.'
        elif rel.startswith('tests/'):
            reason='Synthetic regression for modified behavior and isolation from original layouts.'
        elif rel.startswith('tools/'):
            reason='Create-only reproduction, evaluation, raw logs, versioning and handover report.'
        else:reason='Preserve shared raster-only OCR acquisition as an explicit development route.'
        source_records.append({'path':rel,'reason':reason,'status':'modified' if rel in tracked else 'added',
            'before_sha256':__import__('hashlib').sha256(before).hexdigest() if before else None,'after_sha256':sha(source)})
    (OUT/'code_changes/changes.patch').write_text(''.join(patch),encoding='utf-8',newline='\n')
    replace_json(OUT/'code_changes/modified_files.json',source_records)
    base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    source_digest=__import__('hashlib').sha256(json.dumps(source_records,sort_keys=True).encode()).hexdigest()
    replace_json(OUT/'system_version.json',{'base_git_commit':base,'branch':subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip(),
        'working_tree_committed':False,'changeset_sha256':source_digest,'new_commit_created':False,
        'phase_version_manifests':['extraction/plan.json','field_binding_final/plan.json','rq4/plan.json','baselines/plan.json'],
        'implementation_version':'stacked-clock-development-v4.1 + local-preference-feasibility-v2',
        'status':'DEVELOPMENT_ONLY_NOT_REGISTERED','original_evidence_and_thesis_unchanged':True})
    (OUT/'REPRODUCTION.txt').write_text('''Run from the repository root in PowerShell with the same Python, English Tesseract and local Qwen weights.
No package install is performed by these runners. Review historical/rq4 manifests for exact dependency versions.

1. Keep data_boundary.json and the explicitly listed 20 input rasters; never replace the input allowlist with all PDF pages.
2. For a fresh reproduction, create a separate local copy at the recorded base commit and run `git -c core.autocrlf=false apply --whitespace=nowarn <absolute-path-to-changes.patch>` from that copy. Disabling automatic newline conversion preserves the recorded source checksums. Copy historical/ plus this handover's .gitignore into the fresh copy's outputs/Chapter56_Experiment_Handover directory. Runners create raw files with mode x. V4.1 field ownership changes event IDs and preserves OCR and scores. The exact earlier V4 phase sources are in extraction/source_snapshot.
3. python -B tools/ch56_experiments.py prepare --source-root "C:/Users/Asus/Documents/FYP"
4. python -u -B tools/ch56_experiments.py extraction
5. python -u -B tools/ch56_rq4_experiment.py --model "C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b"
6. python -u -B tools/ch56_baselines_calendar.py --baselines "C:/Users/Asus/Documents/FYP/baseline fyp/baselines"
7. python -u -B tools/ch56_rebind.py
8. python -u -B tools/ch56_test_runner.py baseline --label host
9. python -u -B tools/ch56_test_runner.py current --label host_final
10. python -B tools/ch56_validator_probes.py
11. python -B tools/ch56_build_handover.py

The baseline test runner uses git archive HEAD. To reproduce this baseline after a later commit, archive the base_git_commit from system_version.json instead of HEAD. Apply code_changes/changes.patch only to the recorded base version; the source_snapshot is supplied as an additional recovery source.
Normal Windows host permissions are needed for actual DPAPI/ACL/junction tests. The sandbox results are retained independently, including all failures. Never disable storage safeguards to make these tests pass.
No network model calls, remote calendar writes, gold labels, independent reviewer attestations or formal held-out evaluation are performed.
The 94 unused candidate pages remain quarantined. Their source/cohort/staff/partial-overlap dependency groups, independent completeness, acquisition provenance and formal eligibility must be audited before any test seal. They are not automatically valid tests of the registered Spring 2024 benchmark.
''',encoding='utf-8')
    selected=[r for r in extraction['rows'] if r['method']=='P1' and r['target']=='strict_title_proxy']
    tests=[{'condition':r['condition'],'environment':r['label'],'tests':r['tests_run'],'result':r['result_line']} for r in test_summaries]
    body='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Chapter 5/6 Technical Handover</title>
<style>body{font:16px/1.6 system-ui,sans-serif;max-width:1120px;margin:40px auto;padding:0 24px;color:#20252b}h1{font-size:28px}h2{font-size:21px;margin-top:32px}table{border-collapse:collapse;table-layout:fixed;width:100%;font-size:14px}th,td{padding:9px;text-align:left;border-bottom:1px solid #ccc;overflow-wrap:anywhere}th{background:#f2f4f5}code{overflow-wrap:anywhere}p{max-width:95ch}</style>
<h1>STAIR-Timetable 开发修复与实验交接</h1><p>日期：2026-11-28（Asia/Kuala_Lumpur）。范围：已暴露的 20 页 Spring 2026 开发数据；非正式 held-out 研究结果。未修改 Chapter 1–6、原始数据、历史实验或 baseline 定义。</p>
<h2>结论与证据边界</h2><p>V2 的 62/217 已被既有 V3 的 195/217 更新；本次重新执行 V3 得到同一分数。V4 在相同严格代理规则下为 205/217（94.47%），星期与起止时间三字段保持 217/217。该代理使用 native cell text，包含部分复杂地点，不是独立 course-name gold，更不是完整事件准确率。</p>
<p>P1、B3 和共享堆叠读法的 rule-only 条件相同：三字段 217/217，名称代理 205/217。因此本实验没有观察到约束层带来额外准确率增益。原 B1/B2 在共享 PSM11 条件下仍为 0/217；堆叠方法额外读取裁切图像，不能把不同 OCR 输入的改善全部归因于图模型或约束。</p>
<p>最终 V4.1 另修复课程/地点字段 ownership 的原文范围，保留多行原始课程文字并将地点偏移定位至原文末行。20 页封存 OCR 重新构图后，776 个非空字段范围（含 P1/B3）均与源子串一致，20 页 graph/score parity 成立，指标仍为 217/217 和 205/217。该步骤复用封存 OCR，不伪称新 OCR。首次 replay 因 JSON weekday key 类型出错的日志和脚本保留在 field_binding/，修复后的成功记录在 field_binding_final/。</p>
<h2>提取、baseline 与消融</h2>'''
    body+=table(selected,['variant','tp','fp','fn','precision','recall','f1'])
    body+=table(baselines['rows'],['method','tp','fp','fn','precision','recall','f1','failed_pages'])
    body+='''<p>V4 使用更宽但不跨测量单元格的裁切、更细的色彩角标屏蔽，以及 1.5 倍字符 OCR 缩放。消融保留全部失败；12 项剩余误差主要是 I/l/| 与 O/0，详见 extraction/error_analysis.json。没有通过参考课程字典补字或放宽匹配。原 160 格上限未放宽；新的受限研究读法只接受明确的 26 条竖轴、9 条横轴，最多 72 个有文字区块，独立于原 S2a 路径。</p>
<h2>RQ4 本地生成、偏好与弃答</h2>'''
    body+=table(rq4['conditions'],['condition','schedules','raw_model_preference_matches','guarded_preference_matches','policy_corrections','guarded_coverage','delivered_temporal_or_buffer_violations'])
    body+='''<p>冻结模型权重与旧实验一致。原提示词原始偏好 6/20；显式提供 priority_window 后为 14/20。策略最终输出均 20/20，但须分别标为原始模型与确定性纠正。偏好规则保持为最少工作量、最早星期、最早起点；没有降低评价标准。允许时段须满足原 60 分钟、15 分钟缓冲、30 分钟开始网格及 08:00–18:00 活跃工作日规则。</p>
<p>12 个新构造压力案例全部正确交付；4 个无窗口案例在策略上均弃答，正常路径跳过模型。强制原始模型压力输出另行保留，本次 4/4 弃答。历史提到的 0/2 尚未定位完整两例 raw package，新 4 例不能当作同一组的配对改善。20 个真实开发输入都有窗口，其 no-window 指标为 N/A（分母 0），不是零分或满分。9 个无效探针全部拒绝，3 个有效对照无误拒；这些只证明所列攻击案例，不能宣称覆盖所有无效输出。</p>
<p>新增生产代码防护：无窗口时本地短路；即使模型选中允许 ID，仍复核实际时间、课程缓冲和明确可用范围；严格布尔值防止 schema 强制转换。8 个配对 operational validator 攻击探针中，原版只拒绝 2 个，最终版本拒绝 8 个，有效对照无误拒。raw payload 和两个版本的实际接受/拒绝记录见 rq4/operational_validator_raw.json；它们是合成攻击测试，不是 RQ4 质量分数。</p>
<p>完整课表信任、用户同意、provider 配置和 registered 门禁保持。开发 native proxy 未升级为独立完整课表。没有收集或合成人工 usefulness/factuality 评分，C1 模板事实保留不能代替正式 RQ4 评分。模型载入时观察到 OMP_THREAD_LIMIT=1 与请求的 torch 5 线程不一致，因此记录实际运行时间但不与旧记录作速度改善声明。</p>
<h2>Calendar Sandbox</h2>'''
    body+=table([calendar],['pages','http_200','operations','blocked','write_authorized','external_calendar_calls','approved_or_realized_mutations'])
    body+='''<p>20 页实际机器预测的 217 项预览全部阻止；没有补造日期、来源时区、registered ACCEPT 或 owner approval。合成日历的授权、幂等、重放和撤销案例记录在完整测试日志中，须与这批真实但未授权的预测分开叙述。</p><h2>测试与回归</h2>'''
    body+=table(tests,['condition','environment','tests','result'])
    body+='''<p>原沙箱 baseline 的 5 failures / 292 errors 原样保留；第一次修复版沙箱运行仍为相同失败身份，新增 41 项通过。正常 Windows host 基线 1,517 项全部通过；最终版本（含字段范围修复）1,559 项全部通过，新增 42 项，Node transport security 检查通过。沙箱中部分测试类 setUpClass 失败，导致统计到的 tests_run 少于正常 host。失败身份逐项比较见 tests/comparison.json。运行时间受线程与并行负载影响，本文不将速度差异解释为性能改善。</p>
<h2>94 页隔离与正式实验资格</h2><p>本次只复制并读取 data_boundary.json 允许的 20 张 200 dpi 和 20 张 400 dpi 图片，没有打开剩余 94 页、其文字或对应渲染图。原 source manifest 仅作元数据核对；94 页仍为技术候选，不是已批准正式 test。它们与开发页同属 CUI Lahore Spring 2026 来源/学期/版面家族，可能存在课程、班级、教师及跨视图依赖；exact body 去重不足以证明独立。正式使用前需完成来源核验、分组隔离、独立完整性审核、gold/configuration/scoring freeze 与 test seal，并确认能否回答原 Spring 2024 的 RQ。不得直接称为未见模板泛化证据。</p>
<h2>系统版本与改动</h2>'''
    body+='<p>基线 Git commit：<code>'+escape(base)+'</code>；未创建新 commit。当前工作树以 source snapshot、完整 changes.patch 和 changeset SHA-256 标识：<code>'+source_digest+'</code>。实验各阶段的源码/模型/配置校验值分别保留，不能将历史指标归给尚未提交的最新代码。</p>'
    body+=table(source_records,['path','status','reason'])
    body+='''<h2>交接文件索引与复现</h2><ul><li>historical/：原始对比、review、模型及旧脚本副本；原件未改。</li><li>extraction/：80 份页级推理、图/评分 parity、CSV、错误分析、消融与探索性重采样。</li><li>field_binding_final/：20 份最终 V4.1 重构图、776 项原文范围验证。</li><li>baselines/ 与 baseline_implementations/：原样 baseline 代码、40 份方法级推理、结果和代码 hash。</li><li>rq4/：40 份新生成、完整 prompts/tokens、旧输出 replay、压力与校验探针、C1/最终文案。</li><li>calendar/ 和 calendar_final/：初始与最终各 20 份机器输出阻止预览。</li><li>tests/：baseline/current 完整日志及失败差异。</li><li>code_changes/：修改原因、完整 patch 与源码快照。</li><li>data_boundary.json、system_version.json、artifact_manifest.json：数据边界、系统版本与文件完整性。</li><li>REPRODUCTION.txt：命令和资源前提。</li></ul><p>下一步：团队复核残余错误和字段级 gold；保持 94 页隔离。正式研究的角色、冻结和评分证据闭环后才允许运行 confirmatory evaluation。本交接不能替代独立审核或 supervisor 审批。</p></html>'''
    (OUT/'Final_Technical_Report.html').write_text(body,encoding='utf-8')
    (OUT/'README.txt').write_text('Open Final_Technical_Report.html first. This is a development-only handover, not a completed formal research evaluation. Read data_boundary.json and system_version.json before citing any metric. No thesis documents were edited. Raw files are immutable/create-only; derived reports may be regenerated.\n',encoding='utf-8')
    files=[]
    for path in sorted(OUT.rglob('*')):
        rel=path.relative_to(OUT)
        if path.is_file() and 'baseline_source' not in rel.parts and '__pycache__' not in rel.parts and path.name!='artifact_manifest.json':
            files.append({'path':rel.as_posix(),'bytes':path.stat().st_size,'sha256':sha(path)})
    replace_json(OUT/'artifact_manifest.json',{'files':files,'self_hash_excluded':True,
        'baseline_archive_excluded':'Baseline commit identifies the reconstructed source; transient test scratch files are not research artifacts.'})
    print('Built report, source bundle and manifest:',len(files),'files',flush=True)


if __name__=='__main__':main()
