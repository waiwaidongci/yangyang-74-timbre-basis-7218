import numpy as np

from .spec import HARMONICS


def assess_take(take, model, noise_threshold):
    item = {
        "key": take.key,
        "register": take.register,
        "note_midi": take.note,
        "take_label": take.label,
        "noise_fraction": round(take.noise_fraction, 5),
    }
    if take.total_energy == 0:
        return {**item, "action": "manual_review", "reason": "silent_capture"}
    if not model or not model.lowest_note <= take.note <= model.highest_note:
        return {**item, "action": "manual_review", "reason": "no_reference_for_range"}

    coefficient_rows, residual_rows = model.basis.decompose(take.harmonics[None, :])
    coefficients, deviations = coefficient_rows[0], residual_rows[0]
    error = float(np.linalg.norm(deviations))
    largest = np.argsort(-np.abs(deviations), kind="stable")[:3]
    item.update(
        residual=round(error, 5),
        residual_threshold=round(model.threshold, 5),
        dominant_basis=int(np.argmax(coefficients)) + 1 if coefficients.sum() else None,
        basis_contributions=[round(float(value / coefficients.sum()), 5) for value in coefficients]
        if coefficients.sum() else [],
        largest_harmonic_deviations=[
            {"harmonic": HARMONICS[index], "share_delta": round(float(deviations[index]), 5)}
            for index in largest
        ],
    )
    if take.noise_fraction >= noise_threshold:
        return {**item, "action": "record_noise", "reason": "noise_fraction",
                "threshold_factor": round(take.noise_fraction / noise_threshold, 5)}
    if error >= model.threshold:
        return {**item, "action": "record_voicing", "reason": "harmonic_shape",
                "threshold_factor": round(error / model.threshold, 5)}
    return {**item, "action": "approve", "reason": "within_reference_limits"}


def rank_recaptures(items):
    queued = [item for item in items if item["action"] in {"record_noise", "record_voicing"}]
    queued.sort(key=lambda item: (-item["threshold_factor"], item["key"]))
    for index, item in enumerate(queued, start=1):
        item["recapture_rank"] = index
