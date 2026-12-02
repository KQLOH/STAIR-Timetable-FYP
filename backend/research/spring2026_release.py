"""Amendment-specific, opt-in Spring 2026 evidence and release checks."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from backend.models.evidence import ContractModel
from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256, safe_path, source_for_page
from backend.research.models import Digest, Finding, Identifier, ResearchBundle
from backend.research.readiness import _assess_pre01
from backend.research.spring2026_venue import SESSION_IDS, validate_policy
from backend.review.selection import verify_validation

VERSION = 'spring2026-amendment-v1'
DEVELOPMENT_PAGES = frozenset((8, 12, 18, 26, 29, 51, 53, 54, 64, 77, 80, 119, 127, 140, 150, 151, 166, 183, 187, 202))
SPRING2026_SOURCE_SHA256 = '33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c'


class AmendmentReceiptOnly(ValueError):
    """A genuine decision receipt was supplied where a release record is required."""


class FileEvidence(ContractModel):
    path: Identifier
    sha256: Digest

    def verify(self, root):
        path = safe_path(root, self.path)
        if path.stat().st_size == 0 or file_sha256(path) != self.sha256:
            raise ValueError('Required evidence changed or is empty')


class Agreement(ContractModel):
    supervisor: Identifier
    agreed_at: AwareDatetime
    communication: Identifier
    scope: Identifier
    conditions: str
    evidence: FileEvidence


class ReportedAgreement(ContractModel):
    """Actual agreement reported by the project owner, with exact scope still required."""

    provenance: Literal['PROJECT_OWNER_REPORT']
    scope: Identifier
    conditions: str
    evidence: FileEvidence


class Amendment(ContractModel):
    schema_version: Literal['spring2026-amendment-v1']
    development_only_closure: bool
    split_seed: int = Field(ge=0)
    audit_frame: Literal['reserve', 'all_timetables']
    negative_controls: Literal['authorised_17', 'unavailable', 'pending']
    approved_partition: FileEvidence
    decisions: dict[str, Agreement | ReportedAgreement]
    allowed_early_r002_decoder: bool = False
    allow_extraction_without_generation: bool = False
    unknown_development_venues: FileEvidence | None = None
    parent_amendment: FileEvidence | None = None

    @model_validator(mode='after')
    def required_decisions(self):
        if not {'D1', 'D2', 'D5'} <= self.decisions.keys() or self.decisions.keys() - {f'D{i}' for i in range(1, 9)}:
            raise ValueError('An actual D1, D2 and D5 agreement record is required')
        if self.negative_controls != 'pending' and 'D4' not in self.decisions:
            raise ValueError('Negative-control disposition needs an actual D4 decision')
        if self.allowed_early_r002_decoder and 'D3' not in self.decisions:
            raise ValueError('Early decoder-only release requires D3 approval')
        if self.allow_extraction_without_generation and 'D6' not in self.decisions:
            raise ValueError('Separate generation freeze timing requires D6 approval')
        return self


def load_amendment(file: Path, evidence_root: Path, trusted_digest: str):
    """The trusted digest is obtained from the recorded actual agreement, not the candidate package."""
    if file_sha256(file) != trusted_digest:
        raise ValueError('Amendment record does not match the externally trusted digest')
    raw = file.read_bytes()
    document = json.loads(raw)
    if isinstance(document, dict) and document.get('schema_version') == 'spring2026-project-owner-confirmation-v1':
        raise AmendmentReceiptOnly(
            '--amendment received a project-owner decision receipt. Use the Spring 2026 amendment '
            'that binds the receipt to the applicable D2 closure and audit scope and approved partition.'
        )
    amendment = Amendment.model_validate_json(raw)
    for key, decision in amendment.decisions.items():
        if isinstance(decision, Agreement) and decision.agreed_at > datetime.now(timezone.utc):
            raise ValueError('Pending or future agreement cannot release evaluation')
        decision.evidence.verify(evidence_root)
        if isinstance(decision, ReportedAgreement):
            receipt = json.loads(safe_path(evidence_root, decision.evidence.path).read_bytes())
            recorded = receipt.get('decisions', {}).get(key, {})
            if (receipt.get('schema_version') != 'spring2026-project-owner-confirmation-v1'
                    or receipt.get('provenance') != decision.provenance or not receipt.get('reported_statement')
                    or recorded.get('status') != 'AGREED' or recorded.get('scope') != decision.scope
                    or recorded.get('conditions') != decision.conditions):
                raise ValueError(f'{key} scope and conditions must match the owner’s actual agreement record')
            if key == 'D2' and (recorded.get('audit_frame') != amendment.audit_frame
                                or (amendment.development_only_closure
                                    and recorded.get('development_only_closure') is not True)):
                raise ValueError('D2 must bind the independent audit frame and any staged early closure')
    amendment.approved_partition.verify(evidence_root)
    if amendment.unknown_development_venues is not None:
        amendment.unknown_development_venues.verify(evidence_root)
        validate_policy(json.loads(safe_path(evidence_root, amendment.unknown_development_venues.path).read_bytes()))
    if amendment.parent_amendment is not None:
        amendment.parent_amendment.verify(evidence_root)
        parent = load_amendment(safe_path(evidence_root, amendment.parent_amendment.path), evidence_root,
                                amendment.parent_amendment.sha256)
        # Additional branch authorisations do not retroactively change the
        # development/data/scoring protocol or require fabricated timestamps.
        frozen_fields = ('development_only_closure','split_seed','audit_frame','approved_partition','unknown_development_venues')
        if any(getattr(parent,k)!=getattr(amendment,k) for k in frozen_fields):
            raise ValueError('A branch extension cannot change the frozen source/scoring scope')
        if any(amendment.decisions.get(k)!=v for k,v in parent.decisions.items()):
            raise ValueError('A branch extension cannot rewrite previously approved decisions')
    return amendment


class ApprovedScope:
    def __init__(self, amendment, stage, trusted_digest, approved_pages, authorized_team_actors=(), closure_amendment_digests=()):
        self.amendment = amendment
        self.stage = stage
        self.split_seed = amendment.split_seed
        self.trusted_digest = trusted_digest
        self.approved_pages = approved_pages
        self.authorized_team_actors = tuple(authorized_team_actors)
        self.closure_amendment_digests = frozenset((trusted_digest,*closure_amendment_digests))

    def audit_pages(self, pages):
        selected = {'validation', 'test'} if self.amendment.audit_frame == 'reserve' else {'development', 'validation', 'test'}
        return tuple(page for page in pages if page.partition in selected)

    def allows_unknown_venue(self, page, session_id, verification, artifacts):
        policy = self.amendment.unknown_development_venues
        return bool(policy and page and page.partition == 'development'
                    and page.page_number == 12 and session_id in SESSION_IDS.values()
                    and any((artifact := artifacts.get(i)) and artifact.kind == 'protocol_amendment'
                            and artifact.sha256 == policy.sha256 for i in verification.evidence_ids))

    def check_membership(self, bundle):
        counts = Counter(page.partition for page in bundle.pages)
        expected = {'development': 20}
        if self.stage == 'corpus':
            expected |= {'validation': 29, 'test': 65}
            if self.amendment.negative_controls == 'authorised_17':
                expected['excluded'] = 17
        findings = []
        if counts != expected:
            findings.append(Finding(code='SPRING2026_APPROVED_ALLOCATION_MISMATCH'))
        pages = [p for p in bundle.pages if p.partition != 'excluded']
        actual_members = {(p.page_number, p.dependency_group, p.partition) for p in pages}
        expected_members = {members for members in self.approved_pages
                            if self.stage == 'corpus' or members[2] == 'development'}
        if actual_members != expected_members:
            findings.append(Finding(code='SPRING2026_APPROVED_PARTITION_MEMBERSHIP_MISMATCH'))
        if ({p.page_number for p in pages if p.partition == 'development'} != DEVELOPMENT_PAGES
                or len({p.page_number for p in pages}) != len(pages)
                or any(getattr(source_for_page(bundle.sources, p), 'original_sha256', None) != SPRING2026_SOURCE_SHA256 for p in pages)):
            findings.append(Finding(code='SPRING2026_SOURCE_OR_EXPOSED_FRAME_MISMATCH'))
        if self.stage == 'corpus' and len({p.dependency_group for p in pages if p.partition != 'development'}) != 93:
            findings.append(Finding(code='SPRING2026_WHOLE_GROUP_FRAME_MISMATCH'))
        # The closure artifact must bind the approved scope used by the verifier.
        closure = bundle.closure_attestation
        evidence = {a.artifact_id: a for a in bundle.artifacts}
        if closure is None or not any(evidence.get(i) and evidence[i].kind == 'protocol_amendment'
                                      and evidence[i].sha256 in self.closure_amendment_digests for i in closure.evidence_ids):
            findings.append(Finding(code='SPRING2026_CLOSURE_NOT_BOUND_TO_APPROVED_AMENDMENT'))
        return findings


def verify_pre01(bundle: ResearchBundle, evidence_root: Path, amendment_path: Path, trusted_digest: str, *, stage):
    amendment = load_amendment(amendment_path, evidence_root, trusted_digest)
    if stage not in {'development', 'corpus'} or (stage == 'development' and not amendment.development_only_closure):
        raise ValueError('Development-scope PRE-01 is not approved')
    allocation_path = safe_path(evidence_root, amendment.approved_partition.path)
    allocation = json.loads(allocation_path.read_bytes())['pages']
    approved_pages = {(page['page_number'], page['dependency_group'], page['partition']) for page in allocation}
    if (len(approved_pages) != len(allocation) or Counter(page[2] for page in approved_pages) !=
            {'development': 20, 'validation': 29, 'test': 65}):
        raise ValueError('Attached Spring 2026 allocation is not the exact approved 20/29/65 manifest')
    authorized_team_actors = ()
    decision = amendment.decisions['D2']
    if isinstance(decision, ReportedAgreement):
        receipt = json.loads(safe_path(evidence_root, decision.evidence.path).read_bytes())
        clarification = receipt.get('decisions', {}).get('D2', {}).get('verification_role_clarification', {})
        if (clarification.get('provenance') == 'PROJECT_OWNER_REPORT'
                and clarification.get('external_verifier_required') is False
                and set(clarification.get('eligible_verifiers', ())) == {'HS', 'KQ'}
                and clarification.get('reported_statement')):
            authorized_team_actors = ('HS', 'KQ', 'HS-KQ-team-as-reported-by-project-owner')
    ancestors=[];ancestor=amendment
    while ancestor.parent_amendment is not None:
        ancestors.append(ancestor.parent_amendment.sha256)
        ancestor=load_amendment(safe_path(evidence_root,ancestor.parent_amendment.path),evidence_root,ancestor.parent_amendment.sha256)
    scope = ApprovedScope(amendment, stage, trusted_digest, approved_pages, authorized_team_actors, ancestors)
    report = _assess_pre01(bundle, evidence_root, amended_scope=scope)
    return amendment, report


BRANCH_EVIDENCE = {
    'R001': {'shared_ocr', 'baseline_registry', 'strict_evaluator', 'negative_control_disposition'},
    'R002_DECODER': {'shared_ocr', 'matched_ablation_registry', 'strict_evaluator'},
    'R002_FFPR': {'complete_schedule_cohort', 'calendar_source_authority', 'ffpr_evaluator'},
    'R003_POLICY': {'common_ledger', 'correctness_oracle', 'policy_registry'},
    'R003_CALENDAR': {'common_ledger', 'correctness_oracle', 'calendar_authorisation', 'final_state_oracle', 'sandbox_initial_state'},
    'R005': {'complete_schedule_cohort', 'provider_privacy', 'provider_settings', 'independent_review_procedure'},
    'R006': {'shared_ocr', 'ablation_registry', 'degradation_registry', 'strict_evaluator'},
}


class Release(ContractModel):
    schema_version: Literal['spring2026-amendment-v1']
    approved_amendment_sha256: Digest
    corpus_pre01_digest: Digest
    pre02_digest: Digest
    pre03_digest: Digest
    configuration_digest: Digest
    recorded_at: AwareDatetime
    operator: Identifier
    branch: Literal['R001', 'R002_DECODER', 'R002_FFPR', 'R003_POLICY', 'R003_CALENDAR', 'R005', 'R006']
    artifacts: dict[str, FileEvidence]
    configuration_files: dict[str, FileEvidence]


def verify_release(release, *, amendment_path, trusted_digest, evidence_root, corpus_bundle,
                   development_bundle, development, pre02, validation, pre03):
    """Validate technical R000 scope. Does not grant calendar or student-host authority."""
    amendment, corpus = verify_pre01(corpus_bundle, evidence_root, amendment_path, trusted_digest, stage='corpus')
    if corpus.status != 'READY':
        raise ValueError('The exact Spring 2026 corpus PRE-01 is not ready')
    if development_bundle == corpus_bundle:
        development_closure = corpus
        original_development = corpus_bundle
    else:
        _, development_closure = verify_pre01(development_bundle, evidence_root, amendment_path, trusted_digest, stage='development')
        original_development = development_bundle
    staged_ids = {p.page_id for p in corpus_bundle.pages if p.partition == 'development'}
    staged_workflows = tuple(sorted((w for w in original_development.workflows if w.page_id in staged_ids), key=lambda w: w.page_id))
    final_workflows = tuple(sorted((w for w in corpus_bundle.workflows if w.page_id in staged_ids), key=lambda w: w.page_id))
    if development_closure.status != 'READY' or staged_workflows != final_workflows:
        raise ValueError('The approved development workflow changed before corpus release')
    if development.origin != 'AUTHENTIC' or validation.origin != 'INDEPENDENT_VALIDATION_CLAIM':
        raise ValueError('Only authentic selection inputs may release evaluation')
    if development.pre01_artifact_digest != digest(development_closure.model_dump(mode='json')):
        raise ValueError('Selection lacks the exact verified development PRE-01 chain')
    config, tau = verify_validation(pre03, validation, pre02, development)
    if config.provider_id != 'spring2026-capped-m4-features-v1' or config.penalty_weight != 1:
        raise ValueError('Amended scope requires its registered D5 routing configuration')
    from backend.research.frozen_development_ledger import FrozenDevelopmentLedger
    if isinstance(development,FrozenDevelopmentLedger):
        development.verify_source_frames({p.page_id:source_for_page(original_development.sources,p).original_sha256
            for p in original_development.pages if p.partition=='development'},
            {a.sha256 for a in original_development.gold_freeze.artifacts if a.kind=='gold_manifest'})
        development_populations=()
    else:development_populations=(c.rows for c in development.candidates)
    for bundle, name, populations in ((original_development, 'development', development_populations),
                                       (corpus_bundle, 'validation', [validation.rows])):
        pages = {p.page_id: p for p in bundle.pages if p.partition == name}
        gold = {artifact.sha256 for artifact in bundle.gold_freeze.artifacts if artifact.kind == 'gold_manifest'}
        for rows in populations:
            if {r.source_page_id for r in rows} != set(pages) or any(
                    r.reference_digest not in gold or r.source_sha256 != source_for_page(bundle.sources, pages[r.source_page_id]).original_sha256
                    for r in rows):
                raise ValueError('Selection frames or frozen reference lineage differ')
    if (release.approved_amendment_sha256 != trusted_digest or release.corpus_pre01_digest != digest(corpus.model_dump(mode='json'))
            or release.pre02_digest != pre02['integrity_digest'] or release.pre03_digest != pre03['integrity_digest']
            or release.configuration_digest != config.checksum()):
        raise ValueError('R000 record does not bind the verified configuration and corpus')
    pre02_at = datetime.fromisoformat(pre02['recorded_at'])
    pre03_at = datetime.fromisoformat(pre03['recorded_at'])
    if pre02_at < max(original_development.closure_attestation.recorded_at, original_development.gold_freeze.frozen_by.recorded_at):
        raise ValueError('PRE-02 predates development reference closure')
    if pre03_at < max(pre02_at, corpus_bundle.closure_attestation.recorded_at, corpus_bundle.gold_freeze.frozen_by.recorded_at):
        raise ValueError('PRE-03 predates validation reference closure or PRE-02')
    if not (max(pre03_at, corpus_bundle.closure_attestation.recorded_at)
            <= release.recorded_at <= datetime.now(timezone.utc)):
        raise ValueError('Release chronology is invalid')
    branch = release.branch
    decision = {'R001': 'D4', 'R002_FFPR': 'D3', 'R003_POLICY': 'D7', 'R003_CALENDAR': 'D7', 'R005': 'D6'}.get(branch)
    if decision and decision not in amendment.decisions:
        raise ValueError(f'{branch} requires an actual {decision} decision')
    if branch == 'R001' and amendment.negative_controls == 'pending':
        raise ValueError('R001 negative-control disposition is still pending')
    if branch == 'R005' and 'D3' not in amendment.decisions:
        raise ValueError('R005 needs approved common cohort selection')
    if 'provider_privacy' not in release.artifacts and not amendment.allow_extraction_without_generation:
        raise ValueError('The approved protocol still requires early provider/privacy freeze')
    required = BRANCH_EVIDENCE[branch] | {'code_manifest', 'dependency_manifest'}
    if branch == 'R002_DECODER' and not amendment.allowed_early_r002_decoder:
        required |= {'complete_schedule_cohort'}
    if not required <= release.artifacts.keys():
        raise ValueError('Applicable release evidence is missing')
    for artifact in release.artifacts.values():
        artifact.verify(evidence_root)
    from backend.review.registration import _verify_runtime_files
    if release.configuration_files.keys() != config.artifacts.keys():
        raise ValueError('R000 needs the complete frozen configuration file set')
    for artifact in release.configuration_files.values():
        artifact.verify(evidence_root)
    runtime_manifest=json.loads(safe_path(evidence_root,release.artifacts['code_manifest'].path).read_bytes())
    for item in [*runtime_manifest.get('evaluation_adapter_files',()),*runtime_manifest.get('verifier_files',())]:
        FileEvidence.model_validate(item).verify(evidence_root)
    runtime_root=runtime_manifest.get('selected_production_root')
    _verify_runtime_files(config, {name: safe_path(evidence_root, artifact.path)
                                   for name, artifact in release.configuration_files.items()}, evidence_root,
                          frozen_code_root=safe_path(evidence_root,runtime_root) if runtime_root else None)
    if 'complete_schedule_cohort' in required:
        record = json.loads(safe_path(evidence_root, release.artifacts['complete_schedule_cohort'].path).read_bytes())
        schedules = record['schedules']
        test_ids = {p.page_id for p in corpus_bundle.pages if p.partition == 'test'}
        team_basis = record.get('verification_basis') == 'D2_AUTHORIZED_TEAM'
        decision_record = amendment.decisions['D2']
        d2_receipt = json.loads(safe_path(evidence_root,decision_record.evidence.path).read_bytes())
        d2_roles = d2_receipt.get('decisions',{}).get('D2',{}).get('verification_role_clarification',{})
        if team_basis and not (d2_roles.get('external_verifier_required') is False
                               and set(d2_roles.get('eligible_verifiers',()))=={'HS','KQ'}):
            raise ValueError('Cohort team verification lacks actual D2 authorisation')
        def verified_schedule(schedule):
            if team_basis:
                roles=schedule.get('team_verification_ids',{})
                return (set(roles)=={'HS','KQ'} and all(roles.values()) and roles['HS']!=roles['KQ']
                        and schedule.get('independent_blind_review_claimed') is False)
            return (schedule.get('independent_review_id') and schedule.get('primary_review_id')
                    and schedule['independent_review_id']!=schedule['primary_review_id'])
        if (len(schedules) != 20 or len({s['schedule_id'] for s in schedules}) != 20
                or any(not s['source_page_ids'] or not set(s['source_page_ids']) <= test_ids
                       or not verified_schedule(s) or not s['eligible'] for s in schedules)):
            raise ValueError('R002/R005 cohort must bind twenty independently verified eligible test schedules')
    return {'status': 'READY_FOR_BRANCH', 'branch': branch, 'tau': tau, 'release_digest': digest(release.model_dump(mode='json'))}
