from unittest import TestCase

from app.models.submission import BlockResult
from app.services.diagnostic import WARNING, diagnostic_warning


def result(block_id: str, correct: bool) -> BlockResult:
    return BlockResult(block_id=block_id, is_correct=correct, feedback="", hint=None)


class DiagnosticWarningTests(TestCase):
    def test_threshold_counts_each_ever_incorrect_block_once(self) -> None:
        first = [result(str(index), False) for index in range(3)]
        retries = [result("0", False), result("1", True), result("2", False)]
        self.assertIsNone(diagnostic_warning([first, retries]))
        self.assertEqual(diagnostic_warning([first, retries, [result("3", False), result("3", True)]]), WARNING)
