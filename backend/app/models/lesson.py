import re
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


MAX_WIDGET_TITLE_LENGTH = 100
MAX_WIDGET_DESCRIPTION_LENGTH = 300
# A widget shares the lesson's 4096-token model budget, so its markup stays small.
MAX_WIDGET_HTML_LENGTH = 3000
MIN_WIDGET_HEIGHT = 160
MAX_WIDGET_HEIGHT = 560

# The sandbox and CSP on the client are the security boundary. These patterns only reject
# widgets that would try to load or send something and therefore cannot work offline.
# createElementNS() needs these namespace URIs; they are identifiers, not requests.
XML_NAMESPACE_PATTERN = re.compile(
    r"https?://www\.w3\.org/(?:2000/svg|1999/xlink|1999/xhtml|1998/Math/MathML)",
    re.IGNORECASE,
)
FORBIDDEN_WIDGET_PATTERNS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"\b(?:https?|wss?):\s*//",
    r"\bjavascript:",
    # Relative URLs resolve against the lesson page, so only inline images are allowed.
    r"(?:\.|<[^>]*\s)src\s*=(?!=)(?!\s*[\"']?\s*data:image/)",
    r"\bhref\s*=(?!=)(?!\s*[\"']?\s*#)",
    # Even a "#id" link reloads the lesson page inside the frame, so widgets use buttons.
    r"<\s*a\b[^>]*\bhref\b",
    r"\.\s*href\s*=(?!=)",
    r"(?:\.|<[^>]*\s)(?:action|formaction|srcset|poster)\s*=(?!=)",
    r"url\((?!\s*[\"']?\s*(?:data:|#))",
    r"@import",
    r"<\s*(?:iframe|frame|object|embed|link|base|form|meta)\b",
    r"\bfetch\s*\(",
    r"\b(?:XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\b",
    r"\bimport\s*\(",
    # The widget CSP has no 'unsafe-eval', so such code would never run.
    r"\beval\s*\(|\bnew\s+Function\b",
    r"\b(?:localStorage|sessionStorage|indexedDB)\b",
    r"\bdocument\s*\.\s*(?:cookie|write)",
    r"(?<![\w.])(?:window|self|top|parent|globalThis|document)\s*\.\s*(?:open|location)\b",
    r"(?<![\w.])location\s*\.\s*(?:href|assign|replace)\b",
))


def find_widget_violation(html: str) -> str | None:
    """Return a short reason why widget markup cannot run offline, or None if it can."""
    if len(html) > MAX_WIDGET_HTML_LENGTH:
        return "widget markup is too long"
    searchable = XML_NAMESPACE_PATTERN.sub("", html)
    for pattern in FORBIDDEN_WIDGET_PATTERNS:
        if pattern.search(searchable):
            return "widget markup references the network or browser storage"
    return None


class WidgetContent(ContractModel):
    title: str = Field(min_length=1, max_length=MAX_WIDGET_TITLE_LENGTH)
    description: str = Field(min_length=1, max_length=MAX_WIDGET_DESCRIPTION_LENGTH)
    html: str = Field(min_length=1)
    height: int = Field(ge=MIN_WIDGET_HEIGHT, le=MAX_WIDGET_HEIGHT)

    @model_validator(mode="after")
    def check_markup(self) -> "WidgetContent":
        if not self.title.strip() or not self.description.strip() or not self.html.strip():
            raise ValueError("widget text fields must not be blank")
        violation = find_widget_violation(self.html)
        if violation:
            raise ValueError(violation)
        return self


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


class WidgetBlock(LessonBlock):
    type: Literal["widget"]
    content: WidgetContent


PublicBlock = Annotated[
    TheoryBlock | CodeBlock | MultipleChoiceBlock | TextInputBlock | PracticeBlock | WidgetBlock,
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
