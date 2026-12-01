from app.models.learning import Direction, Specialization
from app.services.reference_course import COURSE_TOPIC, DIRECTION_ID, SPECIALIZATION_ID


def learning_directions() -> list[Direction]:
    return [
        Direction(
            id=DIRECTION_ID,
            title="Программирование",
            specializations=[Specialization(id=SPECIALIZATION_ID, title=COURSE_TOPIC)],
        ),
        Direction(id="english", title="Английский язык", specializations=[]),
        Direction(id="neural-networks", title="Работа с нейросетями", specializations=[]),
        Direction(id="exam-preparation", title="Подготовка к экзамену", specializations=[]),
    ]


def catalog_topic(direction_id: str | None, specialization_id: str | None) -> str | None:
    for direction in learning_directions():
        if direction.id != direction_id:
            continue
        if specialization_id is None:
            if direction.id == DIRECTION_ID:
                return COURSE_TOPIC
            return direction.title
        for specialization in direction.specializations:
            if specialization.id == specialization_id:
                return specialization.title
    return None


def starter_direction_for_topic(topic: str) -> str | None:
    normalized = topic.strip().casefold()
    names = {"python": "programming", "разговорный английский": "english"}
    for direction in learning_directions():
        names[direction.title.casefold()] = direction.id
        for specialization in direction.specializations:
            names[specialization.title.casefold()] = direction.id
    return names.get(normalized)
