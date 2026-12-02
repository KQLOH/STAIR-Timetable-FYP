"""Development feasibility and preference policy; never unassisted model accuracy."""
import json
import math

VERSION = 'local-preference-feasibility-v2'


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def interval(value):
    return (isinstance(value, (list, tuple)) and len(value) == 2
            and all(integer(v) for v in value) and 0 <= value[0] < value[1] <= 1440)


def workload_minutes(busy):
    """Union occupancy; invalid source intervals must never create free time."""
    if not isinstance(busy, dict) or len(busy) > 7:
        raise ValueError('INVALID_BUSY_CONTEXT')
    result = [0] * 7
    count = 0
    for day, intervals in busy.items():
        if not integer(day) or not 0 <= day < 7 or not isinstance(intervals, (list, tuple)):
            raise ValueError('INVALID_BUSY_CONTEXT')
        count += len(intervals)
        if count > 512 or any(not interval(pair) for pair in intervals):
            raise ValueError('INVALID_BUSY_INTERVALS')
        stop = 0
        for start, end in sorted(intervals):
            result[day] += max(0, end - max(start, stop))
            stop = max(stop, end)
    return result


def safe_windows(options, busy, minimum_buffer=15, *, availability=None, duration=60):
    """Check exact duration, availability and half-open buffered busy intervals.

    Invalid individual proposals are excluded; invalid source context raises.
    No model-proposed time is shifted to make it fit.
    """
    workload_minutes(busy)
    if (not isinstance(options, dict) or len(options) > 512
            or not integer(minimum_buffer) or not 0 <= minimum_buffer <= 1440
            or not integer(duration) or not 1 <= duration <= 1440):
        raise ValueError('INVALID_FEASIBILITY_CONTEXT')
    if availability is not None:
        workload_minutes(availability)
    valid = {}
    for key, value in options.items():
        if (not isinstance(key, str) or not 1 <= len(key) <= 100
                or not isinstance(value, (list, tuple)) or len(value) != 3):
            continue
        day, start, end = value
        if not integer(day) or not 0 <= day < 7 or not interval((start, end)):
            continue
        if end - start != duration:
            continue
        if availability is not None and not any(a <= start and end <= b for a, b in availability.get(day, ())):
            continue
        if all(end <= a-minimum_buffer or start >= b+minimum_buffer for a, b in busy.get(day, ())):
            valid[key] = (day, start, end)
    return valid


def choose_priority(options, workloads):
    """Least scheduled minutes, then the earliest day and start time."""
    if (len(workloads) != 7 or any(isinstance(v, bool) or not isinstance(v, (int, float))
            or not math.isfinite(v) or v < 0 for v in workloads)):
        raise ValueError('INVALID_WORKLOAD')
    return min(options, key=lambda key: (workloads[options[key][0]], *options[key], key))


def decide(options, busy, workloads, action_ids, raw, *, availability=None, minimum_buffer=15, duration=60):
    result = {'version': VERSION, 'window': None, 'action': None, 'corrected': False,
              'proposed_window': None, 'model_output_used': False}
    try:
        actual_workloads = workload_minutes(busy)
        if list(workloads) != actual_workloads:
            raise ValueError('WORKLOAD_SOURCE_MISMATCH')
        eligible = safe_windows(options, busy, minimum_buffer, availability=availability, duration=duration)
    except (ValueError, TypeError):
        return {**result, 'status': 'INVALID_CONTEXT'}
    if not eligible:
        return {**result, 'status': 'DETERMINISTIC_NO_WINDOW'}
    try:
        output = json.loads(raw)
    except (ValueError, TypeError):
        return {**result, 'status': 'INVALID_MODEL_OUTPUT'}
    if (not isinstance(output, dict) or set(output) != {'window', 'action'}
            or not isinstance(output['window'], str) or output['window'] not in eligible
            or not isinstance(output['action'], str) or output['action'] not in action_ids):
        return {**result, 'status': 'INVALID_MODEL_OUTPUT'}
    priority = choose_priority(eligible, actual_workloads)
    return {**result, 'status': 'RECOMMENDATION', 'window': priority, 'action': output['action'],
            'corrected': priority != output['window'], 'proposed_window': output['window'],
            'model_output_used': True}
