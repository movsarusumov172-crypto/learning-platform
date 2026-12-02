from typing import Literal

from pydantic import Field, model_validator

from app.models import ContractModel


class MentorMaterial(ContractModel):
    text: str = Field(min_length=1, max_length=12000)

    @model_validator(mode="after")
    def text_not_blank(self):
        if not self.text.strip():
            raise ValueError("material text must not be blank")
        return self


class MentorContext(ContractModel):
    page: str = Field(min_length=1, max_length=500)
    topic: str = Field(default="", max_length=200)
    direction: str = Field(default="", max_length=200)
    material: MentorMaterial | None = None
    path_id: str | None = Field(default=None, max_length=100)
    lesson_id: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def lesson_requires_path(self):
        if self.lesson_id is not None and self.path_id is None:
            raise ValueError("lesson_id requires path_id")
        return self


class MentorRequest(ContractModel):
    question: str = Field(min_length=1, max_length=2000)
    context: MentorContext


class DiagnosticStart(ContractModel):
    level: Literal["easy", "normal", "hard"]
