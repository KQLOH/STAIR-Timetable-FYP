"""Opt-in provider candidate selection using the existing validated schedule facts."""

from collections import defaultdict
from datetime import datetime
from itertools import islice, zip_longest
from zoneinfo import ZoneInfo

from backend.analysis.grounded import provider_input


def diversified_provider_input(request, result):
    """Retain up to 12 safe candidates by round-robin across local calendar days."""
    payload = provider_input(request, result)
    timezone = ZoneInfo(payload['scope']['timezone'])
    per_day = defaultdict(list)
    for index, recommendation in enumerate(
        row for row in result['recommendations'] if row['type'] == 'OPTIONAL_STUDY_WINDOW'
    ):
        window = {'window_id': f'W{index}', **recommendation['window']}
        start = datetime.fromisoformat(window['start'])
        per_day[start.astimezone(timezone).date()].append(window)

    queues = [sorted(per_day[day], key=lambda window: datetime.fromisoformat(window['start']))
              for day in sorted(per_day)]
    candidates = (window for layer in zip_longest(*queues) for window in layer if window is not None)
    return {**payload, 'allowed_windows': list(islice(candidates, 12))}
