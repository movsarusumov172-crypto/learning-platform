from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.models import ContractModel


def reject_explicit_null(value: object) -> object:
    if value is None:
        raise ValueError("omit this field when it has no value")
    return value


OptionalText = Annotated[str | SkipJsonSchema[None], BeforeValidator(reject_explicit_null)]
OptionalFlag = Annotated[bool | SkipJsonSchema[None], BeforeValidator(reject_explicit_null)]


class TheoryContent(ContractModel):
    format: Literal["markdown"]
    body: str


class CodeContent(ContractModel):
    language: str
    code: str


class ChoiceOption(ContractModel):
    id: str
    text: str


class MultipleChoiceContent(ContractModel):
    prompt: str
    options: list[ChoiceOption]

    @model_validator(mode="after")
    def check_option_ids(self) -> "MultipleChoiceContent":
        if len({option.id for option in self.options}) != len(self.options):
            raise ValueError("option IDs must be unique within the block")
        return self


class TextInputContent(ContractModel):
    prompt: str
    placeholder: OptionalText = Field(default_factory=lambda: None)
    multiline: OptionalFlag = Field(default_factory=lambda: None)


class PracticeContent(ContractModel):
    prompt: str
    language: OptionalText = Field(default_factory=lambda: None)
    instructions: OptionalText = Field(default_factory=lambda: None)


class LessonBlock(ContractModel):
    id: str


class TheoryBlock(LessonBlock):
    type: Literal["theory"]
    content: TheoryContent


class CodeBlock(LessonBlock):
    type: Literal["code"]
    content: CodeContent


class MultipleChoiceBlock(LessonBlock):
    type: Literal["multiple_choice"]
    content: MultipleChoiceContent


class TextInputBlock(LessonBlock):
    type: Literal["text_input"]
    content: TextInputContent


class PracticeBlock(LessonBlock):
    type: Literal["practice"]
    content: PracticeContent


PublicBlock = Annotated[
    TheoryBlock | CodeBlock | MultipleChoiceBlock | TextInputBlock | PracticeBlock,
    Field(discriminator="type"),
]


class PublicLesson(ContractModel):
    contract_version: Literal["1.0"]
    id: str
    path_id: str
    title: str
    status: Literal["not_started", "in_progress", "submitted", "completed"]
    blocks: list[PublicBlock]

    @model_validator(mode="after")
    def check_block_ids(self) -> "PublicLesson":
        if len({block.id for block in self.blocks}) != len(self.blocks):
            raise ValueError("block IDs must be unique within the lesson")
        return self

    def to_public_payload(self) -> dict[str, object]:
        return self.model_dump(mode="json", exclude_none=True)
