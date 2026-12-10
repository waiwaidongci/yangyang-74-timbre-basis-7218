import time

from fastapi import APIRouter, Depends

from src.domain.analysis import compute
from src.schemas.requests import BatchInput
from src.services.auth import current_user
from src.services.validation import checked_rows, checked_settings

router = APIRouter(prefix='/api/batches', tags=['现场批量分析'])


def _run(body: BatchInput) -> dict:
    rows = checked_rows(body.rows)
    settings = checked_settings(body.settings)
    started = time.perf_counter()
    result = compute(rows, settings)
    result['elapsed_ms'] = round((time.perf_counter() - started) * 1000, 2)
    return result


@router.post('/analyze')
def analyze_batch(body: BatchInput, _user=Depends(current_user)):
    """同步执行一批（演示库 128 参考 + 候选）并给齐分流结果。"""
    return _run(body)


@router.post('')
def analyze_batch_root(body: BatchInput, _user=Depends(current_user)):
    return _run(body)
