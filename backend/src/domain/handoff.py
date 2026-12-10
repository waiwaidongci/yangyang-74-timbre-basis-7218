"""棚次版本与交接单的纯业务规则。

- 同名数据版本属于同一棚次（DOMAIN 口径之外的交接版本线）。
- 晚到补测只改动旧单上原本要补录的一条：按记录键比对两个版本的规范化行。
- 交接单在领单瞬间固化清单快照；重试只取回同一份快照，不随新版签字改换内容。
- 与较新版本存在差异的补录键标记为争议记录，首波不派工（withheld），
  其余补录项正常派工（dispatch）。
"""

from src.utils.content import canonical_json

RECAPTURE_ACTIONS = ("record_noise", "record_voicing")

DISPATCH_READY = "dispatch"
DISPATCH_WITHHELD = "withheld"
DISPATCH_NOT_RECAPTURE = "not_recapture"

HOLD_REASON_DISPUTED = "disputed_supplement_pending_signoff"


def rows_by_key(rows):
    return {row["key"]: row for row in rows}


def diff_versions(old_rows, new_rows):
    """返回两个同名版本之间按 key 对齐的差异。

    比较使用规范化 JSON，避免浮点表示或键顺序造成假差异。
    """
    old = rows_by_key(old_rows or [])
    new = rows_by_key(new_rows or [])
    common = sorted(set(old) & set(new))
    changed_keys = [
        key for key in common
        if canonical_json(old[key]) != canonical_json(new[key])
    ]
    return {
        "changed_keys": changed_keys,
        "added_keys": sorted(set(new) - set(old)),
        "removed_keys": sorted(set(old) - set(new)),
    }


def queued_items(result_items, actions=None):
    """从计算结果中取出进入补录队列的条目，保持补录优先顺序。"""
    selected = [
        item for item in result_items
        if not actions or item.get("action") in actions
    ]
    queued = [item for item in selected if item.get("action") in RECAPTURE_ACTIONS]
    queued.sort(key=lambda item: (
        -float(item.get("threshold_factor") or 0.0), item["key"]
    ))
    return queued


def build_snapshot(run_result, actions=None, disputed_keys=None, base_version=None,
                   latest_version=None, new_version_signed=False):
    """构造领单时刻的不可变交接清单快照（纯数据，可直接 JSON 持久化）。"""
    disputed = set(disputed_keys or [])
    snapshot_items = []
    for item in queued_items(run_result.get("items", []), actions):
        entry = dict(item)
        if item["key"] in disputed:
            entry["dispatch_state"] = DISPATCH_WITHHELD
            entry["dispatched"] = False
            entry["hold_reason"] = HOLD_REASON_DISPUTED
        else:
            entry["dispatch_state"] = DISPATCH_READY
            entry["dispatched"] = True
        snapshot_items.append(entry)

    dispatch_items = [item["key"] for item in snapshot_items
                      if item["dispatch_state"] == DISPATCH_READY]
    withheld_items = [item["key"] for item in snapshot_items
                      if item["dispatch_state"] == DISPATCH_WITHHELD]
    return {
        "schema": "yangyang-handover-snapshot/v1",
        "base_version": base_version or {},
        "latest_version": latest_version or {},
        "new_version_signed": bool(new_version_signed),
        "disputed_keys": sorted(disputed),
        "items": snapshot_items,
        "dispatch_keys": dispatch_items,
        "first_wave_keys": list(dispatch_items),
        "withheld_keys": withheld_items,
        "counts": {
            "queued": len(snapshot_items),
            "dispatch": len(dispatch_items),
            "dispatched": len(dispatch_items),
            "withheld": len(withheld_items),
        },
    }


def gate_decision(*, has_existing_order, has_signed_newer_version):
    """第一张交接单的开单边界。

    返回 (allowed, reason_code)：
    - 已有单子：重试取回原单，永远放行且不改内容；
    - 新版已签字生效且本单尚未开出第一张：旧计算单不得再开第一张；
    - 其余情况允许开单。
    """
    if has_existing_order:
        return True, "replay"
    if has_signed_newer_version:
        return False, "old_run_superseded_by_signed_session_version"
    return True, "first_issue"
