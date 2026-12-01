from collections.abc import Iterable

from app.models.submission import BlockResult

WARNING = "Некоторые задания оказались непростыми. Продолжим и проверим, подходит ли уровень"


def diagnostic_warning(attempts: Iterable[Iterable[BlockResult]]) -> str | None:
    """Count each block that was ever answered incorrectly once across attempts."""
    incorrect_blocks = {
        result.block_id
        for attempt in attempts
        for result in attempt
        if not result.is_correct
    }
    return WARNING if len(incorrect_blocks) > 3 else None
