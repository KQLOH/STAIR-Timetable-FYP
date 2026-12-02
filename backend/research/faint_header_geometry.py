"""Experimental fallback for directly visible faint stacked timetable rules."""

import numpy as np

from backend.layout.ruled_capture import _runs, visible_grid


def recover_stacked_grid(image, page):
    """Measure a full narrow header inside the table's pixel-supported boundary."""
    pixels = np.asarray(image.convert('L'))
    for threshold in (185, 210, 230):
        observed = visible_grid(image, page.words, pixel_threshold=threshold)
        ys = observed['ys']
        if len(ys) != 9:
            continue
        top, bottom = ys[:2]
        if bottom - top <= 8:
            continue
        measures = (pixels[top + 4:bottom - 4] < threshold).mean(axis=0)
        xs = _runs(measures >= .82)
        if len(xs) != 26 or any(min(abs(x - measured) for measured in xs) > 3 for x in observed['xs']):
            continue
        spacing = np.diff(xs[1:])
        if spacing.min() <= 8 or np.ptp(spacing) > 8:
            continue
        # The existing reader still verifies weekday text and the clock axis.
        return page.model_copy(update={
            'grid': {**page.grid, 'status': 'MEASURED', 'xs': xs, 'ys': ys,
                     'pixel_threshold': threshold, 'separator_policy': 'FAINT_DIRECT_HEADER_RULES'},
        })
    return None
