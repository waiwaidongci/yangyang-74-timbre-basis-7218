TITLE = "弦窗音源·数字管风琴采样补录分流"
SUMMARY = "从已签收的数字音源采样提取音色基，找出应补录的噪底或谐波偏差，生成采样棚优先单。"
ALG = "按音栓拟合非负矩阵分解与留出残差校准"

HARMONICS = tuple(f"h{order}" for order in range(1, 9))
NOISE_BANDS = ("gap_mid", "gap_high")
FIELDS = {
    "register": "text",
    "note_midi": "integer",
    "take_label": "text",
    **dict.fromkeys((*HARMONICS, *NOISE_BANDS), "nonnegative"),
}
SETTINGS = {
    "basis_count": (2, 1, 4),
    "residual_multiplier": (1.8, 1.0, 6.0),
    "noise_fraction": (0.07, 0.01, 0.35),
}
REQUIRED_GROUPS = ("reference", "candidate")
ACTIONS = ("approve", "record_noise", "record_voicing", "manual_review")
