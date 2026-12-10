import json

from sqlalchemy import func, select

from src.domain.seed import demo
from src.models.base import Session
from src.models.datasets import Dataset
from src.schemas.requests import DatasetInput
from src.services.datasets import describe, save


def seed_data():
    sample = DatasetInput(name='固定演示样本 v1', rows=demo())
    with Session.begin() as db:
        dataset, inserted = save(db, sample, 'seed')
        count = db.scalar(select(func.count(Dataset.id)))
        return {**describe(dataset), 'inserted': inserted, 'dataset_count': count}


if __name__ == '__main__':
    print(json.dumps(seed_data(), ensure_ascii=False))
