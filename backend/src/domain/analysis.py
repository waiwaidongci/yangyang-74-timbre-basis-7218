from collections import Counter

from .calibration import calibrate
from .spec import SETTINGS
from .spectra import split_takes
from .triage import assess_take, rank_recaptures


def compute(rows: list[dict], settings: dict) -> dict:
    params = {key: settings.get(key, limits[0]) for key, limits in SETTINGS.items()}
    raw_count = params["basis_count"]
    if int(raw_count) != raw_count:
        raise ValueError("basis_count must be a whole number")
    references, candidates = split_takes(rows)
    models = {
        register: calibrate(takes, int(raw_count), params["residual_multiplier"])
        for register, takes in sorted(references.items())
    }
    items = [
        assess_take(take, models.get(take.register), params["noise_fraction"]) for take in candidates
    ]
    rank_recaptures(items)
    return {
        "metrics": {
            "noise_threshold": params["noise_fraction"],
            "registers": {name: model.summarize() for name, model in models.items()},
            "action_counts": dict(Counter(item["action"] for item in items)),
        },
        "items": items,
    }
