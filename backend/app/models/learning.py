from typing import Literal

from pydantic import model_validator

from app.models import ContractModel

Level = Literal["beginner", "intermediate", "advanced"]


class CreatePath(ContractModel):
    direction_id: str | None = None
    specialization_id: str | None = None
    custom_topic: str | None = None
    current_level: Level
    diagnostic_level: Literal["easy", "normal", "hard"] | None = None
    learning_goal: str

    @model_validator(mode="after")
    def check_source(self) -> "CreatePath":
        if (self.direction_id is None) == (self.custom_topic is None):
            raise ValueError("select a direction or enter a custom topic")
        if self.specialization_id is not None and self.direction_id is None:
            raise ValueError("a specialization requires a direction")
        for value in (self.direction_id, self.specialization_id, self.custom_topic, self.learning_goal):
            if value is not None and not value.strip():
                raise ValueError("source, specialization and learning goal must be non-empty")
        return self


class Specialization(ContractModel):
    id: str
    title: str


class Direction(ContractModel):
    id: str
    title: str
    specializations: list[Specialization]


class Directions(ContractModel):
    directions: list[Direction]


class ErrorDetail(ContractModel):
    code: str
    message: str
    details: dict[str, object]


class ErrorEnvelope(ContractModel):
    error: ErrorDetail


class MapLesson(ContractModel):
    id: str
    title: str
    status: Literal["locked", "available", "in_progress", "completed"]


class MapStage(ContractModel):
    id: str
    title: str
    lessons: list[MapLesson]


class LearningPath(ContractModel):
    id: str
    title: str
    topic: str
    current_level: Level
    learning_goal: str
    status: Literal["generating", "active", "failed", "completed"]
    stages: list[MapStage]


class Progress(ContractModel):
    completed_lessons: int
    total_lessons: int
