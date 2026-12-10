"""现场批量分流负载自检：演示库 128 条参考 + 2400 条候选。

候选来自不同设备，频带读数分别沿用原单位或整体放大 1000 倍、
缩小 10^6 / 10^9 倍；断言单批从开始分析到给齐分流结果不超过 300ms，
且单位缩放不改变动作与补录排名。

运行（在 backend/ 目录）：

    python -m scripts.batch_load_check
"""

import sys
import time

import numpy as np

from src.domain.analysis import compute
from src.domain.seed import PROFILES
from src.domain.spec import HARMONICS

REFERENCE_PER_REGISTER = 64  # 两个音栓各 32 音级 × 2 条通过记录 = 128
CANDIDATE_COUNT = 2400
LATENCY_LIMIT_MS = 300.0
DEVICE_SCALES = (1.0, 1e3, 1e-6, 1e-9)


def _band_row(key, group, register, note, label, harmonics, gaps, scale):
    values = {field: float(value) * scale for field, value in zip(HARMONICS, harmonics)}
    values["gap_mid"] = float(gaps[0]) * scale
    values["gap_high"] = float(gaps[1]) * scale
    values.update({"register": register, "note_midi": note, "take_label": label})
    return {"key": key, "group": group, "values": values}


def build_batch(seed=20261210, scaled=True):
    rng = np.random.default_rng(seed)
    rows = []
    for register, (soft, bright) in PROFILES.items():
        soft = np.asarray(soft, dtype=float)
        bright = np.asarray(bright, dtype=float)
        for note in range(48, 80):  # 32 个音级
            for capture in (1, 2):  # 每音级两条通过记录
                share = rng.uniform(0.06, 0.94)
                shape = share * soft + (1 - share) * bright
                profile = np.maximum(0.01, shape + rng.normal(0, 0.21, len(shape)))
                gain = rng.uniform(0.76, 1.21)
                rows.append(_band_row(
                    f"ref-{register}-{note}-{capture}", "reference", register, note,
                    f"archive-{capture}", profile * gain, (0.38, 0.2), 1.0))
    for index in range(CANDIDATE_COUNT):
        register = "principal8" if index % 2 == 0 else "flute4"
        soft, bright = (np.asarray(p, dtype=float) for p in PROFILES[register])
        share = rng.uniform(0.1, 0.9)
        profile = np.maximum(0.0, share * soft + (1 - share) * bright
                             + rng.normal(0, 0.25, len(soft)))
        note = int(rng.integers(48, 80))
        scale = DEVICE_SCALES[index % len(DEVICE_SCALES)] if scaled else 1.0
        rows.append(_band_row(
            f"LOAD-{index:04d}", "candidate", register, note, f"cap-{index}",
            profile, (rng.uniform(0.2, 0.6), rng.uniform(0.15, 0.4)), scale))
    return rows


def main():
    scaled_rows = build_batch(scaled=True)
    plain_rows = build_batch(scaled=False)

    # 预热一次（NMF 拟合路径与首次调用开销），计时只覆盖稳定的单批分析。
    compute(scaled_rows, {})

    started = time.perf_counter()
    result = compute(scaled_rows, {})
    elapsed_ms = (time.perf_counter() - started) * 1000

    plain = compute(plain_rows, {})
    scaled_decision = {
        item["key"]: (item["action"], item.get("recapture_rank")) for item in result["items"]
    }
    plain_decision = {
        item["key"]: (item["action"], item.get("recapture_rank")) for item in plain["items"]
    }
    scale_invariant = scaled_decision == plain_decision

    print(f"references=128 candidates={CANDIDATE_COUNT}")
    print(f"elapsed_ms={elapsed_ms:.1f} (limit {LATENCY_LIMIT_MS:.0f})")
    print(f"action_counts={result['metrics']['action_counts']}")
    print(f"scale_invariant={scale_invariant} scales={DEVICE_SCALES}")

    if len(result["items"]) != CANDIDATE_COUNT:
        print("FAIL: candidate count mismatch", file=sys.stderr)
        return 1
    if elapsed_ms > LATENCY_LIMIT_MS:
        print(f"FAIL: batch latency {elapsed_ms:.1f}ms exceeds {LATENCY_LIMIT_MS}ms", file=sys.stderr)
        return 1
    if not scale_invariant:
        print("FAIL: device unit scaling changed routing decisions", file=sys.stderr)
        return 1
    print("BATCH LOAD CHECK PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
