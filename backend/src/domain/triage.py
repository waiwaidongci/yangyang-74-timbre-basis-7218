import numpy as np

from .spec import HARMONICS

# 进入补录队列的动作；噪底与音色两类待补录项参与排队与派工。
RECAPTURE_ACTIONS = ("record_noise", "record_voicing")


def _base_item(take):
    return {
        "key": take.key,
        "register": take.register,
        "note_midi": take.note,
        "take_label": take.label,
        "noise_fraction": round(take.noise_fraction, 5),
    }


def _decide_action(item, take, error, model, noise_threshold):
    # 同时超出噪底与音色阈值时优先检查噪底（DOMAIN 口径）。
    if take.noise_fraction >= noise_threshold:
        item.update(
            action="record_noise",
            reason="noise_fraction",
            threshold_factor=round(take.noise_fraction / noise_threshold, 5),
        )
        return
    if error >= model.threshold:
        item.update(
            action="record_voicing",
            reason="harmonic_shape",
            threshold_factor=round(error / model.threshold, 5),
        )
        return
    item.update(action="approve", reason="within_reference_limits")


def assess_take(take, model, noise_threshold):
    """单条评估，输出字段与历史口径保持一致。"""
    item = _base_item(take)
    if take.total_energy == 0:
        item.update(action="manual_review", reason="silent_capture")
        return item
    if not model or not model.lowest_note <= take.note <= model.highest_note:
        item.update(action="manual_review", reason="no_reference_for_range")
        return item

    coefficient_rows, residual_rows = model.basis.decompose(take.harmonics[None, :])
    coefficients, deviations = coefficient_rows[0], residual_rows[0]
    error = float(np.linalg.norm(deviations))
    largest = np.argsort(-np.abs(deviations), kind="stable")[:3]
    coefficient_sum = float(coefficients.sum())
    item.update(
        residual=round(error, 5),
        residual_threshold=round(model.threshold, 5),
        dominant_basis=int(np.argmax(coefficients)) + 1 if coefficient_sum else None,
        basis_contributions=[round(float(value / coefficient_sum), 5) for value in coefficients]
        if coefficient_sum
        else [],
        largest_harmonic_deviations=[
            {"harmonic": HARMONICS[index], "share_delta": round(float(deviations[index]), 5)}
            for index in largest
        ],
    )
    _decide_action(item, take, error, model, noise_threshold)
    return item


def assess_batch(takes, models, noise_threshold):
    """按音栓把全部候选的频带比例一次性送入固定音色基。

    同一音栓的候选共享一次矩阵分解，避免 2400 次单条 sklearn 调用的
    固定开销；动作、原因、补录排名与首偏差谐波等业务结论与
    ``assess_take`` 一致（MU 求解在批量/单行下仅有末位浮点差异），
    且与设备整体增益/单位缩放无关——谐波比例与间隙带占比在读取时
    已按同一总能量归一化。
    """
    items = [_base_item(take) for take in takes]
    grouped = {}
    for index, take in enumerate(takes):
        item = items[index]
        if take.total_energy == 0:
            item.update(action="manual_review", reason="silent_capture")
            continue
        model = models.get(take.register)
        if not model or not model.lowest_note <= take.note <= model.highest_note:
            item.update(action="manual_review", reason="no_reference_for_range")
            continue
        grouped.setdefault(take.register, []).append(index)

    for register, indexes in grouped.items():
        model = models[register]
        matrix = np.asarray([takes[index].harmonics for index in indexes], dtype=float)
        coefficient_rows, residual_rows = model.basis.decompose(matrix)
        for local, index in enumerate(indexes):
            take = takes[index]
            item = items[index]
            coefficients = coefficient_rows[local]
            deviations = residual_rows[local]
            error = float(np.linalg.norm(deviations))
            largest = np.argsort(-np.abs(deviations), kind="stable")[:3]
            coefficient_sum = float(coefficients.sum())
            item.update(
                residual=round(error, 5),
                residual_threshold=round(model.threshold, 5),
                dominant_basis=int(np.argmax(coefficients)) + 1 if coefficient_sum else None,
                basis_contributions=[
                    round(float(value / coefficient_sum), 5) for value in coefficients
                ]
                if coefficient_sum
                else [],
                largest_harmonic_deviations=[
                    {"harmonic": HARMONICS[order], "share_delta": round(float(deviations[order]), 5)}
                    for order in largest
                ],
            )
            _decide_action(item, take, error, model, noise_threshold)
    return items


def rank_recaptures(items):
    queued = [item for item in items if item["action"] in RECAPTURE_ACTIONS]
    queued.sort(key=lambda item: (-item["threshold_factor"], item["key"]))
    for index, item in enumerate(queued, start=1):
        item["recapture_rank"] = index
