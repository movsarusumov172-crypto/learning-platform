# API contract v1.0

**Status:** Approved by the project owner on 2026-12-01. The team must review and implement this shared contract consistently. Any change requires agreement from affected owners and a version update.

## Normative documents

`CONTENT_CONTRACT.md` is the canonical definition of lesson blocks, public lesson data,
private assessment data, and the internal AI Engine interface. This document defines the HTTP
surface and references those definitions. If a lesson payload example conflicts with the content
contract, the content contract takes precedence and the conflict must be corrected before release.

## Transport conventions

- Frontend communicates with Backend using HTTP and JSON under `/api/v1`.
- AI Engine is an internal Backend Python module. It has no public HTTP endpoint.
- IDs are strings. Timestamps, when present, use ISO 8601 UTC.
- Errors use `{ "error": { "code": "...", "message": "...", "details": {} } }`.
- Never return correct answers, answer keys, grading rubrics, hidden criteria, or model prompts
  in responses intended for Frontend.

## Routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/directions` | List directions and specializations. |
| `POST` | `/api/v1/learning-paths` | Generate a path from a direction or custom topic, level, and goal. |
| `GET` | `/api/v1/learning-paths/{path_id}` | Read the learning map and lesson states. |
| `POST` | `/api/v1/learning-paths/{path_id}/lessons/{lesson_id}/start` | Start or resume a lesson and return its public blocks. |
| `POST` | `/api/v1/lessons/{lesson_id}/submissions` | Submit responses to public interactive blocks for evaluation. |
| `GET` | `/api/v1/learning-paths/{path_id}/progress` | Read saved progress. |

Authentication, pagination, asynchronous generation, idempotency, and exact HTTP status codes
remain transport-level decisions to be recorded before implementing the affected routes; they do
not change the v1.0 lesson content shape.

## Create path request

```json
{
  "direction_id": "direction-1",
  "specialization_id": "specialization-1",
  "custom_topic": null,
  "current_level": "beginner",
  "learning_goal": "Build a small program"
}
```

Exactly one source is selected: a direction and optional specialization, or a non-empty custom
topic. `current_level` is `beginner`, `intermediate`, or `advanced`. The goal is non-empty.

## Learning path response

```json
{
  "id": "path-1",
  "title": "Python foundations",
  "topic": "Python programming",
  "current_level": "beginner",
  "learning_goal": "Build a small program",
  "status": "active",
  "stages": [
    {
      "id": "stage-1",
      "title": "Core concepts",
      "lessons": [
        { "id": "lesson-1", "title": "Variables", "status": "available" }
      ]
    }
  ]
}
```

Path states are `generating`, `active`, `failed`, `completed`. Lesson states are `locked`,
`available`, `in_progress`, `completed`. The ordered `stages` and `lessons` arrays define map order.

## Public lesson response

```json
{
  "contract_version": "1.0",
  "id": "lesson-1",
  "path_id": "path-1",
  "title": "Variables",
  "status": "in_progress",
  "blocks": [
    {
      "id": "block-1",
      "type": "theory",
      "content": { "format": "markdown", "body": "A variable gives a value a name." }
    },
    {
      "id": "block-2",
      "type": "multiple_choice",
      "content": {
        "prompt": "Which is a valid Python variable name?",
        "options": [
          { "id": "option-a", "text": "user_name" },
          { "id": "option-b", "text": "2user" }
        ]
      }
    }
  ]
}
```

The ordered `blocks` array is the sole public lesson sequence. The lesson response has no `content`
or `tasks` sibling fields. The block union and exact typed payloads are defined in
`CONTENT_CONTRACT.md`. Public interactive blocks expose their IDs and prompts/options, never
correct-answer data or hidden evaluation criteria.

## Submission request and result

```json
{
  "answers": [
    { "block_id": "block-2", "value": { "option_id": "option-a" } }
  ]
}
```

```json
{
  "lesson_id": "lesson-1",
  "status": "completed",
  "score": { "value": 1, "maximum": 1 },
  "feedback": "Correct. A name can contain letters and underscores.",
  "results": [
    {
      "block_id": "block-2",
      "is_correct": true,
      "feedback": "Correct.",
      "hint": null
    }
  ],
  "progress": { "completed_lessons": 1, "total_lessons": 5 }
}
```

Only answerable blocks accept submissions. `multiple_choice` uses an `option_id`; `text_input` and
`practice` use a string `text` value. Theory and code blocks are informational and have no submitted
answer unless a future version explicitly defines otherwise. Submission results may reveal feedback
and correctness after submission, but never the answer key or hidden rubric. Score normalization,
pass threshold, retries, and partial completion are fixed by the internal content contract where
applicable and otherwise require an explicit team decision before implementation.

## Lesson status

Public lesson status is `not_started`, `in_progress`, `submitted`, or `completed`. A successful
start returns a lesson in `in_progress`; submission returns `submitted` or `completed` according
to the agreed completion policy. Path-map lesson availability remains a separate state as above.

## Routes outside the v1.0 core (informative)

Backend also implements routes that are not part of the approved v1.0 core. They are documented
by Backend and become normative only after the affected owners approve them:

- `/api/v1/auth/*`, guest and account sessions, CSRF: `backend/AUTH_API.md`.
- `POST /api/v1/guest-session`, `POST /api/v1/mentor/messages`, and the diagnostic routes under
  `/api/v1/learning-paths/{path_id}/diagnostics`: `backend/MENTOR_API.md`.
- `GET /api/v1/statistics` and `GET /api/v1/learning-paths/{path_id}/statistics`:
  `backend/STATISTICS_API.md`.

As implemented, Backend rejects mutating requests from origins that are not allowed. When the
account session cookie is present, mutating learning requests also require the `X-CSRF-Token`
header obtained from `GET /api/v1/auth/csrf`; guest requests do not. Open questions about these routes are listed in `OPEN_DECISIONS.md`.

## Compatibility rule

Do not introduce a parallel `tasks` array or lesson-level monolithic `content` field. Assessment
records may be stored privately by Backend, keyed by lesson and block IDs. The public lesson is
always serialized from the ordered block list in `CONTENT_CONTRACT.md`.
