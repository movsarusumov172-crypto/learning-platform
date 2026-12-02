from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from app.models import ContractModel
from app.models.submission import BlockResult, TextValue


class PythonWorkspace(ContractModel):
    kind: Literal["python"] = "python"
    starter_code: str = Field(max_length=20000)
    stdin: str = Field(default="", max_length=10000)


class WorkspaceState(ContractModel):
    widget: PythonWorkspace
    answer: TextValue | None
    result: BlockResult | None


class ExerciseSubmission(ContractModel):
    value: TextValue


@dataclass(frozen=True)
class ExerciseAddress:
    path_id: str
    lesson_id: str
    block_id: str
    diagnostic: bool = False

    @property
    def owner_ids(self) -> tuple[str | None, str | None]:
        return (None, self.lesson_id) if self.diagnostic else (self.lesson_id, None)
