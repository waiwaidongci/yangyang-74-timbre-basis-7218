"""交接单领取的便捷入口别名。

主实现位于 :mod:`src.services.handovers`；本模块提供与业务语言直接对应的
函数名，供脚本与验收测试直接调用。
"""

from src.services import handovers
from src.services.handovers import (
    claim_order as claim_handover,
    get_order as get_handover_order,
    list_orders as list_handover_orders,
    order_for_run as get_handover_for_run,
    session_detail as get_session,
    list_sessions as list_sessions,
    release_dispatch_view as release_manifest,
)

__all__ = [
    'claim_handover',
    'get_handover_order',
    'list_handover_orders',
    'get_handover_for_run',
    'get_session',
    'list_sessions',
    'release_manifest',
]
