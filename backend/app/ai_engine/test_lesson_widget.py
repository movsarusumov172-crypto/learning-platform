import json
import unittest
from copy import deepcopy

from engine import MAX_WIDGET_HTML_LENGTH, ProviderError, generate_lesson
from engine import generate_diagnostic_lesson, validate_public_blocks_json


RUBRIC = "Ответ объясняет, что переменная хранит значение под именем"
CORRECT_OPTION = "Связывает имя со значением"
WIDGET_HTML = (
    "<style>button { padding: 8px; }</style>"
    "<p id='counter'>0</p><button id='increment'>+1</button><svg id='plot'></svg>"
    "<script>// Each click shows how a stored value changes.\n"
    "let count = 0;\n"
    "document.getElementById('increment').onclick = () => {\n"
    "  count += 1; document.getElementById('counter').textContent = count;\n"
    "};\n"
    "const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');\n"
    "</script>"
)


class RecordingProvider:
    def __init__(self, response: str) -> None:
        self.response = response
        self.system_prompt = ""

    async def generate(self, *, system_prompt: str, user_data: str, max_output_tokens: int) -> str:
        self.system_prompt = system_prompt
        return self.response


def widget_block(block_id: str = "widget", **content_changes: object) -> dict:
    content = {
        "title": "Счётчик",
        "description": "Нажимай кнопку и смотри, как меняется значение переменной.",
        "html": WIDGET_HTML,
        "height": 240,
    }
    return {"id": block_id, "type": "widget", "content": {**content, **content_changes}}


class LessonWidgetTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.lesson = {
            "blocks": [
                {"id": "theory", "type": "theory",
                 "content": {"format": "markdown", "body": "Переменная хранит значение."}},
                widget_block(),
                {"id": "choice", "type": "multiple_choice", "content": {
                    "prompt": "Что делает переменная?",
                    "options": [{"id": "a", "text": CORRECT_OPTION}, {"id": "b", "text": "Ничего"}],
                }},
                {"id": "text", "type": "text_input", "content": {"prompt": "Объясни"}},
                {"id": "practice", "type": "practice", "content": {"prompt": "Примени"}},
            ],
            "assessments": [
                {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
                {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": RUBRIC}},
                {"block_id": "practice", "evaluation_mode": "semantic",
                 "criteria": {"rubric": "Код создаёт переменную"}},
            ],
        }

    async def generate(self, lesson: dict) -> tuple[dict, RecordingProvider]:
        provider = RecordingProvider(json.dumps(lesson, ensure_ascii=False))
        result = await generate_lesson(
            provider, topic="Python", goal="Основы", level="beginner", course_title="Курс",
            stage_title="Начало", lesson_title="Переменные", lesson_objective="Понять переменные",
        )
        return result, provider

    def without_widgets(self) -> list[dict]:
        return [block for block in self.lesson["blocks"] if block["type"] != "widget"]

    async def test_prompt_allows_one_offline_widget_without_answers(self) -> None:
        _, provider = await self.generate(self.lesson)
        for fragment in ("type=widget", str(MAX_WIDGET_HTML_LENGTH), "без сети", "fetch",
                         "не подсказывает их ответы"):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, provider.system_prompt)

    async def test_valid_widget_keeps_its_position(self) -> None:
        result, _ = await self.generate(self.lesson)
        self.assertEqual(result, self.lesson)

    async def test_invalid_widget_is_dropped_but_lesson_is_kept(self) -> None:
        invalid_widgets = {
            "external script": widget_block(html="<script src='https://cdn.example/a.js'>"),
            "relative image": widget_block(html="<img src='/api/v1/auth/me'>"),
            "protocol-relative link": widget_block(html="<a href='//example.org'>x</a>"),
            "fetch": widget_block(html="<script>fetch('/api/v1/progress')</script>"),
            "websocket": widget_block(html="<script>new WebSocket('wss://x')</script>"),
            "css import": widget_block(html="<style>@import 'x.css';</style>"),
            "storage": widget_block(html="<script>localStorage.setItem('a', 1)</script>"),
            "navigation": widget_block(html="<script>window.location = 'x'</script>"),
            "form": widget_block(html="<form><button>Отправить</button></form>"),
            "anchor link": widget_block(html="<a href='#step'>Дальше</a>"),
            "eval": widget_block(html="<script>eval('1 + 1')</script>"),
            "document write": widget_block(html="<script>document.write('x')</script>"),
            "too long": widget_block(html="<p>" + "x" * MAX_WIDGET_HTML_LENGTH + "</p>"),
            "too high": widget_block(height=2000),
            "height as text": widget_block(height="240"),
            "extra field": {**widget_block(), "answer": "a"},
            "duplicate id": widget_block(block_id="choice"),
            "rubric leak": widget_block(html=f"<p>{RUBRIC}</p>"),
            "option leak": widget_block(description=CORRECT_OPTION.upper()),
            "answer phrase": widget_block(html="<p>Правильный ответ: a</p>"),
        }
        for reason, widget in invalid_widgets.items():
            lesson = deepcopy(self.lesson)
            lesson["blocks"][1] = widget
            with self.subTest(reason=reason), self.assertLogs("engine", "WARNING") as logs:
                result, _ = await self.generate(lesson)
                self.assertEqual(result["blocks"], self.without_widgets())
                self.assertNotIn(RUBRIC, "\n".join(logs.output))

    async def test_only_the_first_valid_widget_is_kept(self) -> None:
        broken = widget_block(block_id="broken", height=10)
        second = widget_block(block_id="second")
        self.lesson["blocks"][1:1] = [broken]
        self.lesson["blocks"].append(second)
        with self.assertLogs("engine", "WARNING"):
            result, _ = await self.generate(self.lesson)
        self.assertEqual([block["id"] for block in result["blocks"]],
                         ["theory", "widget", "choice", "text", "practice"])

    async def test_lesson_without_widget_is_unchanged(self) -> None:
        self.lesson["blocks"] = self.without_widgets()
        result, _ = await self.generate(self.lesson)
        self.assertEqual(result, self.lesson)

    async def test_assessment_for_a_widget_is_dropped_with_the_lesson_kept(self) -> None:
        self.lesson["assessments"].append({
            "block_id": "widget", "evaluation_mode": "semantic",
            "criteria": {"rubric": "Пользуется виджетом"},
        })
        result, provider = await self.generate(self.lesson)
        self.assertEqual([block["id"] for block in result["blocks"]],
                         ["theory", "widget", "choice", "text", "practice"])
        self.assertNotIn("widget", {record["block_id"] for record in result["assessments"]})
        self.assertIn("Для widget не создавай запись в assessments", provider.system_prompt)

    async def test_bad_widget_does_not_hide_invalid_exercises(self) -> None:
        self.lesson["assessments"].pop()
        with self.assertRaises(ProviderError):
            await self.generate(self.lesson)

    async def test_diagnostic_still_rejects_widgets(self) -> None:
        blocks = [
            {"id": f"q{number}", "type": "text_input", "content": {"prompt": f"Вопрос {number}"}}
            for number in range(6)
        ] + [widget_block()]
        draft = {
            "blocks": blocks,
            "assessments": [
                {"block_id": block["id"], "criteria": "Смысл", "correct_option_id": None}
                for block in blocks
            ],
        }
        provider = RecordingProvider(json.dumps(draft, ensure_ascii=False))
        with self.assertRaises(ProviderError):
            await generate_diagnostic_lesson(
                provider, topic="Python", goal="Основы", level="easy", lesson_number=1,
            )

    def test_public_block_validator_applies_widget_rules(self) -> None:
        inline = (
            "<img src = 'data:image/png;base64,AAAA'><svg><use href='#dot'/></svg>"
            "<p>HTTP: запрос. Цикл fetch-decode-execute.</p>"
            "<script>let location = 0; box.top.open = location; const action = 1;</script>"
        )
        for widget in (widget_block(), widget_block(html=inline)):
            with self.subTest(html=widget["content"]["html"]):
                self.assertEqual(validate_public_blocks_json(json.dumps([widget]))[0], widget)
        with self.assertRaises(ValueError):
            validate_public_blocks_json(json.dumps([widget_block(html="<script>fetch()</script>")]))


if __name__ == "__main__":
    unittest.main()
