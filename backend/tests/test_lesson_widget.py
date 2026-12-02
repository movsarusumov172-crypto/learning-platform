import json
from copy import deepcopy
from unittest import TestCase

from pydantic import ValidationError

from app.models.lesson import MAX_WIDGET_HTML_LENGTH, PublicLesson, WidgetContent
from app.models.submission import validate_submission
from app.services.generated_lesson import validate_generated_lesson
from app.services.published_engine import (
    PublishedEngineCourse,
    find_engine_dir,
    load_published_module,
)

LOGGER = "app.services.generated_lesson"
WITH_WIDGET = ["theory", "widget", "choice", "text", "practice"]
WITHOUT_WIDGET = ["theory", "choice", "text", "practice"]
RUBRIC = "Secret rubric: the answer names a stored value"
CORRECT_OPTION = "Stores a value under a name"
WIDGET_HTML = (
    "<p id='counter'>0</p><button id='increment'>+1</button>"
    "<script>// The counter shows how a variable changes.\n"
    "let count = 0;\n"
    "document.getElementById('increment').onclick = () => {\n"
    "  count += 1; document.getElementById('counter').textContent = count;\n"
    "};\n"
    "document.createElementNS('http://www.w3.org/2000/svg', 'svg');</script>"
)


HONEST_WIDGET_PARTS = (
    "<img src = 'data:image/png;base64,AAAA'>",
    "<svg><defs><linearGradient id='g'/></defs><use href='#dot'/>"
    "<rect fill='url(#g)' width='4' height='4'/></svg>",
    "<p>HTTP: запрос и ответ. Цикл fetch-decode-execute.</p>",
    "<script>let location = 0; const box = {top: {open: 1}}; box.top.open += location;",
    "const src = 'abc'; if (src == 'abc') location = 1; const action = 'left';",
    "document.createElementNS('http://www.w3.org/1999/xhtml', 'div');</script>",
)


def widget_block(block_id: str = "widget", **content_changes: object) -> dict:
    content = {
        "title": "Counter",
        "description": "Press the button to change the stored value.",
        "html": WIDGET_HTML,
        "height": 240,
    }
    return {"id": block_id, "type": "widget", "content": {**content, **content_changes}}


def lesson_blocks() -> list[dict]:
    return [
        {"id": "theory", "type": "theory", "content": {"format": "markdown", "body": "Values"}},
        widget_block(),
        {"id": "choice", "type": "multiple_choice", "content": {
            "prompt": "What does a variable do?",
            "options": [{"id": "a", "text": CORRECT_OPTION}, {"id": "b", "text": "Nothing"}],
        }},
        {"id": "text", "type": "text_input", "content": {"prompt": "Explain"}},
        {"id": "practice", "type": "practice", "content": {"prompt": "Practice"}},
    ]


ASSESSMENTS = [
    {"block_id": "choice", "evaluation_mode": "choice", "criteria": {"expected": "a"}},
    {"block_id": "text", "evaluation_mode": "semantic", "criteria": {"rubric": RUBRIC}},
    {"block_id": "practice", "evaluation_mode": "semantic", "criteria": {"rubric": "Valid code"}},
]


class WidgetContentTests(TestCase):
    def test_accepts_self_contained_markup_with_comments_and_svg_namespace(self) -> None:
        content = WidgetContent.model_validate(widget_block()["content"])
        self.assertEqual(content.height, 240)

    def test_rejects_network_access_storage_and_bad_sizes(self) -> None:
        invalid = {
            "external script": {"html": "<script src='https://cdn.example/a.js'></script>"},
            "same-site image": {"html": "<img src='/api/v1/auth/me'>"},
            "link": {"html": "<a href='page'>Next</a>"},
            "css url": {"html": "<style>p { background: url(/x.png); }</style>"},
            "xhr": {"html": "<script>new XMLHttpRequest()</script>"},
            "beacon": {"html": "<script>navigator.sendBeacon('/x')</script>"},
            "cookie": {"html": "<script>alert(document.cookie)</script>"},
            "popup": {"html": "<script>window.open('x')</script>"},
            "anchor link": {"html": "<a href='#top'>Top</a>"},
            "link from script": {"html": "<script>link.href = '#top'</script>"},
            "data script": {"html": "<script src='data:text/javascript,alert(1)'></script>"},
            "eval": {"html": "<script>new Function('return 1')()</script>"},
            "document write": {"html": "<script>document.write('<p>x</p>')</script>"},
            "image srcset": {"html": "<img srcset='a.png 2x'>"},
            "nested frame": {"html": "<iframe></iframe>"},
            "too long": {"html": "x" * (MAX_WIDGET_HTML_LENGTH + 1)},
            "too low": {"height": 20},
            "text height": {"height": "240"},
            "blank title": {"title": " "},
        }
        for reason, changes in invalid.items():
            with self.subTest(reason=reason), self.assertRaises(ValidationError):
                WidgetContent.model_validate(widget_block(**changes)["content"])

    def test_allows_inline_images_svg_references_and_honest_words(self) -> None:
        for html in HONEST_WIDGET_PARTS:
            with self.subTest(html=html):
                content = WidgetContent.model_validate(widget_block(html=html)["content"])
                self.assertEqual(content.html, html)


class GeneratedWidgetTests(TestCase):
    def test_valid_widget_keeps_its_position(self) -> None:
        blocks, _ = validate_generated_lesson(lesson_blocks(), ASSESSMENTS)
        self.assertEqual([block.id for block in blocks], WITH_WIDGET)

    def test_bad_widget_is_dropped_without_logging_private_text(self) -> None:
        bad_widgets = {
            "network": widget_block(html="<script>fetch('/api/v1/progress')</script>"),
            "rubric leak": widget_block(html=f"<p>{RUBRIC}</p>"),
            "option leak": widget_block(description=CORRECT_OPTION.lower()),
            "answer phrase": widget_block(html="<p>The correct answer is a</p>"),
            "duplicate id": widget_block(block_id="choice"),
            "private field": {**widget_block(), "criteria": RUBRIC},
            "revealing id": widget_block(block_id=RUBRIC, html=f"<p>{RUBRIC}</p>"),
        }
        for reason, widget in bad_widgets.items():
            blocks = lesson_blocks()
            blocks[1] = widget
            with self.subTest(reason=reason), self.assertLogs(LOGGER) as logs:
                public, _ = validate_generated_lesson(blocks, ASSESSMENTS)
                self.assertEqual([block.id for block in public], WITHOUT_WIDGET)
                self.assertNotIn(RUBRIC, "\n".join(logs.output))
                self.assertNotIn("fetch", "\n".join(logs.output))

    def test_keeps_only_one_widget(self) -> None:
        blocks = lesson_blocks() + [widget_block(block_id="second")]
        with self.assertLogs(LOGGER):
            public, _ = validate_generated_lesson(blocks, ASSESSMENTS)
        self.assertEqual([block.type for block in public].count("widget"), 1)
        self.assertEqual(public[1].id, "widget")

    def test_assessment_for_a_widget_is_dropped_with_the_lesson_kept(self) -> None:
        widget_record = {"block_id": "widget", "evaluation_mode": "semantic",
                         "criteria": {"rubric": "Uses the widget"}}
        blocks, records = validate_generated_lesson(lesson_blocks(), ASSESSMENTS + [widget_record])
        self.assertEqual([block.id for block in blocks], WITH_WIDGET)
        self.assertNotIn("widget", {record.block_id for record in records})

    def test_widget_does_not_hide_invalid_exercises(self) -> None:
        with self.assertRaises(ValueError):
            validate_generated_lesson(lesson_blocks(), ASSESSMENTS[:-1])

    def test_public_lesson_serializes_widget_but_does_not_accept_answers_for_it(self) -> None:
        blocks, _ = validate_generated_lesson(lesson_blocks(), ASSESSMENTS)
        lesson = PublicLesson.model_validate({
            "contract_version": "1.0", "id": "lesson", "path_id": "path", "title": "Variables",
            "status": "in_progress",
            "blocks": [block.model_dump(exclude_none=True) for block in blocks],
        })
        payload = lesson.to_public_payload()
        self.assertEqual(payload["blocks"][1], widget_block())
        self.assertNotIn(RUBRIC, json.dumps(payload))
        with self.assertRaisesRegex(ValueError, "informational blocks"):
            validate_submission(lesson, {"answers": [
                {"block_id": "widget", "value": {"text": "Anything"}},
            ]})


class LessonProvider:
    def __init__(self, lesson: dict) -> None:
        self.lesson = lesson

    async def generate(self, *, system_prompt, user_data, max_output_tokens):
        return json.dumps(self.lesson)


class PublishedEngineWidgetTests(TestCase):
    def generate(self, blocks: list[dict]) -> list:
        engine_dir = find_engine_dir()
        module = load_published_module(engine_dir)
        provider = LessonProvider({"blocks": blocks, "assessments": deepcopy(ASSESSMENTS)})
        lesson_file = engine_dir / "python_first_lesson.blocks.json"
        engine = PublishedEngineCourse(module, provider, lesson_file)
        public, _ = engine.generate_content(
            topic="Python", goal="Basics", level="beginner", course_title="Course",
            stage_title="Start", lesson_title="Variables", lesson_objective="Understand variables",
        )
        return public

    def test_engine_and_backend_keep_a_valid_widget(self) -> None:
        public = self.generate(lesson_blocks())
        self.assertEqual(public[1].type, "widget")

    def test_engine_drops_a_bad_widget_and_keeps_the_lesson(self) -> None:
        blocks = lesson_blocks()
        blocks[1] = widget_block(html="<script src='https://cdn.example/x.js'></script>")
        with self.assertLogs("_published_learning_ai_engine"):
            public = self.generate(blocks)
        self.assertEqual([block.type for block in public].count("widget"), 0)
        self.assertEqual(len(public), 4)
