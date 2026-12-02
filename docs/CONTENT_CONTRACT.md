# Lesson content contract v1.0

**Status:** Approved by the project owner on 2026-12-01. This is the canonical shared content
contract for Frontend, Backend, and AI Engine. It is versioned together with `API_CONTRACT.md`.
Implementation must not begin against a conflicting lesson shape.

## Core rule

A lesson is an ordered array of typed `blocks`. Array order is the order in which the learner
progresses through the lesson. Every block has a unique lesson-scoped `id`, a required `type`, and
a `content` object whose fields are determined by that type. No parallel `tasks` array or
lesson-level monolithic content field is part of the public lesson format.

```json
{
  "contract_version": "1.0",
  "id": "lesson-variables-01",
  "path_id": "path-python-01",
  "title": "Variables and values",
  "status": "not_started",
  "blocks": []
}
```

`contract_version` is the string `1.0`. IDs are unique within their lesson and stable for the
lesson revision to which answers refer. Unknown block types or malformed type-specific content
must be rejected at the Backend boundary, not silently coerced.

## Block types and typed content

All content fields shown below are required unless explicitly marked optional. Text is UTF-8.
`markdown` is a rendering hint, not executable markup. Code language is an identifier such as
`python` or `cpp`; code text must be rendered as text and never executed by the client.

### `theory`

```json
{
  "id": "block-theory-01",
  "type": "theory",
  "content": { "format": "markdown", "body": "A variable gives a value a name." }
}
```

### `code`

```json
{
  "id": "block-code-01",
  "type": "code",
  "content": { "language": "python", "code": "greeting = 'Hello'\nprint(greeting)" }
}
```

### `multiple_choice`

```json
{
  "id": "block-choice-01",
  "type": "multiple_choice",
  "content": {
    "prompt": "Which name is valid in Python?",
    "options": [
      { "id": "option-a", "text": "user_name" },
      { "id": "option-b", "text": "2user" }
    ]
  }
}
```

Each option ID is unique within the block. The public block does not contain a correct option.

### `text_input`

```json
{
  "id": "block-text-01",
  "type": "text_input",
  "content": {
    "prompt": "In one sentence, what does a variable do?",
    "placeholder": "Write your answer",
    "multiline": true
  }
}
```

`placeholder` and `multiline` are optional; when absent, the client uses an empty placeholder and
single-line input respectively. These presentation defaults do not affect evaluation.

### `practice`

```json
{
  "id": "block-practice-01",
  "type": "practice",
  "content": {
    "prompt": "Write a short program that stores a name and prints it.",
    "language": "python",
    "instructions": "Use one variable and print its value."
  }
}
```

`language` and `instructions` are optional. A practice submission is text, typically source text;
execution and sandboxing are outside this contract and must not be inferred by the client.

### `widget` — proposed v1.1 extension

**Status:** Proposal, awaiting owner approval. It is an additive change: no existing block or
field changes meaning. Until the owner approves v1.1, responses keep `contract_version` `1.0`;
a client that does not know `widget` shows its unsupported-block notice instead.

A widget is a small interactive illustration (visualization, demonstration, mini simulator)
that AI Engine may add to a generated lesson. It is informational, like `theory` and `code`:
it is not answerable and has no private assessment record.

```json
{
  "id": "block-widget-01",
  "type": "widget",
  "content": {
    "title": "Counter",
    "description": "Press the button and watch the stored value change.",
    "html": "<p id='value'>0</p><button id='add'>+1</button><script>...</script>",
    "height": 240
  }
}
```

- `title`: non-empty, at most 100 characters; also the accessible name of the frame.
- `description`: non-empty, at most 300 characters; a text alternative shown under the widget.
- `html`: non-empty, at most 3000 characters. A self-contained `<body>` fragment with inline
  `<style>` and `<script>`. It must not load or send anything: no `http(s)`, `ws(s)` or
  `javascript:` URLs, no `src` other than `data:image/…`, no `<a href>` links (even `#…` reloads
  the lesson page inside the frame; widgets use buttons), no other `href` than SVG `#id`
  references, no `url(...)` other than `data:`/`#`, no `@import`, `fetch`, `XMLHttpRequest`,
  `WebSocket`, `EventSource`, `sendBeacon`, dynamic `import()`, `eval`/`new Function`, browser
  storage, cookies, `document.write`, navigation, forms, `iframe`, `object`, `embed`, `link`,
  `base` or `meta`. XML namespace URIs for SVG, XLink, XHTML and MathML are allowed.
- `height`: integer pixels from 160 to 560.

Rules:

- At most one widget per lesson. It must not solve the lesson's exercises or reveal their
  answers. Backend drops an invalid, duplicate or possibly revealing widget and keeps the rest
  of the lesson; it never fails the whole lesson because of a widget.
- The client renders `html` only inside `<iframe sandbox="allow-scripts" srcdoc=...>` without
  `allow-same-origin`, behind its own Content-Security-Policy
  (`default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:;
  font-src data:; form-action 'none'; base-uri 'none'`). The client builds the document; model
  markup goes only into `<body>`. Because a sandboxed frame may still navigate itself (and its
  own CSP does not survive a navigation), the application pages send
  `Content-Security-Policy: frame-src 'none'`, which blocks every navigation of the widget frame.
  The sandbox and both policies are the security boundary; the content checks above only reject
  widgets that could not work offline.
- A widget is not an exercise: a generated assessment record for a widget ID is discarded and
  never fails the lesson.
- `widget` is not part of diagnostic lessons.

## Submission values

Submissions reference answerable block IDs. Theory and code blocks are informational and cannot be
answered in v1.0. The proposed v1.1 `widget` block is informational as well.

```json
{
  "answers": [
    { "block_id": "block-choice-01", "value": { "option_id": "option-a" } },
    { "block_id": "block-text-01", "value": { "text": "A variable names a stored value." } },
    { "block_id": "block-practice-01", "value": { "text": "name = 'Ada'\nprint(name)" } }
  ]
}
```

`multiple_choice` accepts exactly `{ "option_id": string }`. `text_input` and `practice` accept
exactly `{ "text": string }`. Backend validates answer block IDs and value shape against the
stored lesson revision. Unknown IDs, duplicates, or answers for informational blocks are invalid.

## Public data and private assessment data

The public lesson serializer returns only the lesson envelope and ordered typed blocks defined
here. It must not include correct answers, accepted-answer lists, scoring rubrics, hidden criteria,
grader instructions, private prompts, or provider metadata. Choice options are public; the key
mapping option IDs to correctness is private.

Backend may persist assessment records separately, keyed by lesson revision and block ID. An
internal record may include expected values, rubric, evaluation mode, and any model-only grading
instructions. These records are accessible only to Backend and AI Engine and are never serialized
into a public lesson or map response. AI Engine receives only the private assessment material
needed to evaluate an answer and returns a normalized result to Backend.

After submission, Backend may return per-block `is_correct`, learner-facing `feedback` and `hint`,
score, and progress. Those results must not expose the private criteria or expected answer. Feedback
must be formulated so it does not accidentally reproduce hidden keys where that is not intended.

## Lesson status and progression

Public lesson status is one of `not_started`, `in_progress`, `submitted`, `completed`. Path map
availability is separate: `locked`, `available`, `in_progress`, `completed`. Blocks are traversed
in array order. The client must preserve this order and must not sort blocks by type or ID. Backend
owns state transitions and persisted progress. A block has no independent status field in v1.0;
per-block answer/evaluation state is conveyed by submission responses or progress endpoints.

## Ownership and Python interfaces

- Frontend renders the tagged union and collects submissions using block IDs and the typed values
  above. It never needs private assessment records.
- Backend owns validation, public serialization, persistence, route responses, and state transitions.
  It is the only module that maps private assessment records to a submitted evaluation result.
- AI Engine owns generation and evaluation logic behind internal Python interfaces. Its generated
  lesson output must conform to this block union and include private assessment data separately.

Proposed typed conceptual interface (names illustrative; no code is specified by this document):

```text
generate_lesson(context) -> (PublicLessonBlocks, PrivateAssessmentRecords)
evaluate_answer(block, answer, private_assessment) -> EvaluationResult
```

Backend validates generated public blocks and private records before persistence. An AI Engine
result is internal and must never be returned directly to Frontend.

## Multilingual examples

The schema keys and block types remain stable across languages; learner-facing text and code
language are content values. This Python example includes a `code` block:

```json
{
  "contract_version": "1.0",
  "id": "lesson-python-01",
  "path_id": "path-python",
  "title": "Переменные в Python",
  "status": "in_progress",
  "blocks": [
    {
      "id": "py-theory-01",
      "type": "theory",
      "content": { "format": "markdown", "body": "Переменная связывает имя со значением." }
    },
    {
      "id": "py-code-01",
      "type": "code",
      "content": { "language": "python", "code": "name = 'Ada'\nprint(name)" }
    },
    {
      "id": "py-choice-01",
      "type": "multiple_choice",
      "content": {
        "prompt": "Какое имя допустимо?",
        "options": [
          { "id": "a", "text": "user_name" },
          { "id": "b", "text": "2user" }
        ]
      }
    },
    {
      "id": "py-text-01",
      "type": "text_input",
      "content": { "prompt": "Что хранит переменная?" }
    },
    {
      "id": "py-practice-01",
      "type": "practice",
      "content": {
        "prompt": "Сохрани своё имя и выведи его.",
        "language": "python"
      }
    }
  ]
}
```

This C++ example uses the same content union and a `code` block:

```json
{
  "contract_version": "1.0",
  "id": "lesson-cpp-01",
  "path_id": "path-cpp",
  "title": "Variables in C++",
  "status": "not_started",
  "blocks": [
    {
      "id": "cpp-theory-01",
      "type": "theory",
      "content": { "format": "markdown", "body": "A variable stores a value under a name." }
    },
    {
      "id": "cpp-code-01",
      "type": "code",
      "content": { "language": "cpp", "code": "#include <string>\nstd::string name = \"Ada\";" }
    },
    {
      "id": "cpp-choice-01",
      "type": "multiple_choice",
      "content": {
        "prompt": "Which type stores a whole number?",
        "options": [
          { "id": "a", "text": "int" },
          { "id": "b", "text": "std::string" }
        ]
      }
    },
    {
      "id": "cpp-text-01",
      "type": "text_input",
      "content": { "prompt": "What is a variable?" }
    },
    {
      "id": "cpp-practice-01",
      "type": "practice",
      "content": {
        "prompt": "Declare an integer and display its value.",
        "language": "cpp"
      }
    }
  ]
}
```

English-language example (learner-facing text is English; the schema is unchanged):

```json
{
  "contract_version": "1.0",
  "id": "lesson-english-01",
  "path_id": "path-english",
  "title": "Everyday introductions",
  "status": "not_started",
  "blocks": [
    {
      "id": "en-theory-01",
      "type": "theory",
      "content": { "format": "markdown", "body": "Use 'Hello, my name is...' to introduce yourself." }
    },
    {
      "id": "en-code-01",
      "type": "code",
      "content": { "language": "text", "code": "Hello, my name is Alex." }
    },
    {
      "id": "en-choice-01",
      "type": "multiple_choice",
      "content": {
        "prompt": "Choose a polite greeting.",
        "options": [
          { "id": "a", "text": "Good morning." },
          { "id": "b", "text": "Go away." }
        ]
      }
    },
    {
      "id": "en-text-01",
      "type": "text_input",
      "content": { "prompt": "Introduce yourself in one sentence." }
    },
    {
      "id": "en-practice-01",
      "type": "practice",
      "content": {
        "prompt": "Write a short introduction and greeting.",
        "language": "text"
      }
    }
  ]
}
```

## Versioning and change control

Both content and API documents identify this shared contract as v1.0. Breaking changes to the
block union, field meaning, or submission value shapes require a new contract version. Proposed
changes are reviewed by the affected owners, merged through `dev`, and reflected in both documents
and all applicable `AGENTS.md` instructions in the same change.
