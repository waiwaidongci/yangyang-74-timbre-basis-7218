from sqlalchemy import select

from src.models.audit import Audit


def record(db, actor, event, subject):
    db.add(Audit(actor=actor, event=event, subject=str(subject)))


def recent(db, limit):
    return list(db.scalars(select(Audit).order_by(Audit.id.desc()).limit(limit)))
