"""Matched outcomes and identifiable headroom, never manufactured error cases."""


def matched_headroom(forced, selective):
    if len(forced) != len(selective):
        raise ValueError('UNMATCHED_GROUPS')
    total, control_harm, method_harm = 0, 0, 0
    for a, b in zip(forced, selective, strict=True):
        left = {r['row_id']: r for r in a['rows']}
        right = {r['row_id']: r for r in b['rows']}
        if len(left)!=len(a['rows']) or len(right)!=len(b['rows']) or left.keys()!=right.keys():
            raise ValueError('UNMATCHED_OR_DUPLICATE_ORACLE_ROWS')
        total += len(left)
        control_harm += sum(r['harmful'] for r in left.values())
        method_harm += sum(r['harmful'] for r in right.values())
    return {'rows': total, 'forced_harmful': control_harm, 'selective_harmful': method_harm,
            'strict_improvement_headroom': control_harm,
            'strict_improvement_observed': method_harm < control_harm,
            'floor_limited': control_harm == 0,
            'interpretation': 'Zero baseline loss cannot be strictly reduced; parity is not superiority.' if control_harm==0 else 'A strict gain remains testable on this frame.'}
