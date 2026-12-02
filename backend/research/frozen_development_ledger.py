"""Memory-bounded consumption of an already completed, externally hash-bound PRE-02.

The accepted prior selection and full ledger hashes are mandatory inputs. This
does not select a new configuration or accept an untrusted replacement vector.
"""
from datetime import datetime,timezone
import json
from pathlib import Path

from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256


def candidate_dicts(path):
    """Stream the canonical PRE-02 candidate array, one candidate at a time."""
    decoder=json.JSONDecoder()
    with Path(path).open(encoding='utf-8') as stream:
        buffer=stream.read(1024*1024);prefix='{"candidates":['
        if not buffer.startswith(prefix):raise ValueError('Expected canonical PRE-02 ledger')
        position=len(prefix)
        while True:
            while position<len(buffer) and buffer[position] in ' \r\n\t,':position+=1
            if position==len(buffer):
                buffer=stream.read(1024*1024);position=0
                if not buffer:raise ValueError('Truncated PRE-02 array')
            if buffer[position]==']':return
            while True:
                try:
                    candidate,end=decoder.raw_decode(buffer,position);break
                except json.JSONDecodeError:
                    more=stream.read(1024*1024)
                    if not more:raise ValueError('Truncated PRE-02 candidate')
                    buffer=buffer[position:]+more;position=0
            yield candidate
            position=end
            if position>1024*1024:buffer=buffer[position:];position=0


class FrozenDevelopmentLedger:
    """Trusted completed-stage evidence, with lazy access to all original rows."""
    def __init__(self,ledger_path,selection_path,*,trusted_ledger_sha256,trusted_selection_sha256,selected_configuration):
        self.ledger_path=Path(ledger_path);self.selection_path=Path(selection_path)
        self.trusted_ledger_sha256=trusted_ledger_sha256;self.trusted_selection_sha256=trusted_selection_sha256
        self.configuration=selected_configuration;self._validated=False
        self._verified_frames=set()
        if file_sha256(self.selection_path)!=trusted_selection_sha256:raise ValueError('Accepted PRE-02 record changed')
        self.record=json.loads(self.selection_path.read_text())
        self.origin=self.record['origin'];self.pre01_artifact_digest=self.record['pre01_artifact_digest']

    @property
    def candidates(self):
        from backend.review.selection import DevelopmentCandidate
        for row in candidate_dicts(self.ledger_path):yield DevelopmentCandidate.model_validate(row)

    def verify_record(self,record):
        from backend.review.selection import result_from_development_vector
        if record!=self.record:raise ValueError('PRE-02 differs from the independently supplied accepted record')
        if self._validated:return self.configuration
        if file_sha256(self.ledger_path)!=self.trusted_ledger_sha256 or record['input_digest']!=self.trusted_ledger_sha256:
            raise ValueError('Accepted full PRE-02 ledger changed')
        body={k:v for k,v in record.items() if k!='integrity_digest'}
        if record['integrity_digest']!=digest(body):raise ValueError('PRE-02 integrity mismatch')
        if len(record['candidate_vector'])!=8316 or any(len(v['points'])!=10 for v in record['candidate_vector']):
            raise ValueError('Accepted full registered grid is required')
        expected=result_from_development_vector(record['candidate_vector'],self.origin,self.pre01_artifact_digest,self.trusted_ledger_sha256)
        omit={'recorded_at','integrity_digest'}
        if {k:v for k,v in record.items() if k not in omit}!={k:v for k,v in expected.items() if k not in omit}:
            raise ValueError('Registered PRE-02 tie ordering differs')
        if (record['status']!='SELECTED_NON_THRESHOLD_CONFIGURATION'
                or self.configuration.checksum()!=record['selected_configuration_digest']):
            raise ValueError('Completed PRE-02 selected configuration required')
        stamp=datetime.fromisoformat(record['recorded_at'])
        if stamp.tzinfo is None or stamp>datetime.now(timezone.utc):raise ValueError('Invalid PRE-02 chronology')
        first=next(self.candidates)
        # The current accepted winner is the first lexicographic registered
        # tuple. Do not silently apply this shortcut to a different result.
        if first.configuration.checksum()!=self.configuration.checksum():
            raise ValueError('This bound ledger adapter requires its accepted first-tuple winner')
        self._validated=True
        return self.configuration

    def verify_source_frames(self,pages,gold_hashes):
        """Check every trusted original row, reusing this result across branches."""
        if not self._validated:raise ValueError('Accepted PRE-02 must be verified first')
        key=(tuple(sorted(pages.items())),tuple(sorted(gold_hashes)))
        if key in self._verified_frames:return
        count=0
        for candidate in candidate_dicts(self.ledger_path):
            rows=candidate['rows'];count+=1
            if {r['source_page_id'] for r in rows}!=set(pages) or any(
                r['reference_digest'] not in gold_hashes or r['source_sha256']!=pages[r['source_page_id']] for r in rows):
                raise ValueError('Selection frames or frozen reference lineage differ')
        if count!=8316:raise ValueError('Full original development frame required')
        self._verified_frames.add(key)
