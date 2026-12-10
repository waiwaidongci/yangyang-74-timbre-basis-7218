from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.constants.enums import Decision


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Credentials(Input):
    email: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=128)


class Observation(Input):
    key: str = Field(min_length=1, max_length=100)
    group: str = Field(min_length=1, max_length=40)
    values: dict


class DatasetInput(Input):
    name: str = Field(min_length=1, max_length=100)
    rows: list[Observation] = Field(min_length=1, max_length=5000)


class RunInput(Input):
    dataset_id: int = Field(gt=0)
    settings: dict = Field(default_factory=dict)


class ReviewInput(Input):
    decision: Decision
    note: str = Field(min_length=2, max_length=1000)


class ReleaseInput(Input):
    recipient: str = Field(min_length=2, max_length=100)
    actions: list[str] = Field(default_factory=list, max_length=20)

    @field_validator('actions')
    @classmethod
    def unique_actions(cls, values):
        if len(set(values)) != len(values):
            raise ValueError('交接动作有重复')
        return values


class ClaimInput(Input):
    recipient: str = Field(default='录音棚执行组', min_length=2, max_length=100)
    claim_key: str | None = Field(default=None, min_length=1, max_length=100)
    actions: list[str] = Field(default_factory=list, max_length=20)

    @field_validator('actions')
    @classmethod
    def unique_actions(cls, values):
        if len(set(values)) != len(values):
            raise ValueError('交接动作有重复')
        return values


class BatchInput(Input):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    rows: list[Observation] = Field(min_length=1, max_length=5000)
    settings: dict = Field(default_factory=dict)
