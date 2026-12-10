from sqlalchemy import select

from src.constants.enums import Decision, RunStatus
from src.models.reviews import Review
from src.models.runs import Run
from src.services import handovers
from src.services.audit import record
from src.services.errors import BusinessError


def submit(db, run_id, body, actor):
    run = db.get(Run, run_id, with_for_update=True)
    if run is None:
        raise BusinessError('计算单不存在', 404)
    # 签字生效与旧单首张交接单领取按棚次串行，保证并发边界可线性化。
    dataset_name = handovers.session_name_for_run(db, run_id)
    handovers.acquire_session_lock(db, dataset_name)
    if run.status != RunStatus.SUCCEEDED or run.owner == actor:
        raise BusinessError('只可复核其他人员已完成的计算单', 409)
    existing = db.scalar(select(Review).where(Review.run_id == run_id))
    if existing:
        if (existing.decision, existing.note, existing.by) == (body.decision, body.note, actor):
            return existing
        raise BusinessError('计算单已复核。如需重审，请发起新计算', 409)
    review = Review(run_id=run_id, by=actor, decision=body.decision, note=body.note)
    db.add(review)
    db.flush()
    record(db, actor, f'review.{body.decision}', run_id)
    return review
