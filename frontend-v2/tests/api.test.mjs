import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { ApiError, api } from "../src/api/http.ts";
import {
  askMentor, createPath, ensureLearner, getDirections, getPath, startLesson,
} from "../src/api/learning.ts";
import {
  chooseDiagnosticLevel, completeDiagnostic, submitDiagnostic,
} from "../src/api/diagnostics.ts";
import { getWorkspace, checkExercise } from "../src/api/workspaces.ts";

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const json = (body, status = 200) => Response.json(body, { status });
const path = {
  id: "course", title: "Python", topic: "Python", current_level: "beginner",
  learning_goal: "Learn", status: "active", stages: [],
};

test("simultaneous first loads share CSRF and guest establishment", async () => {
  let csrfCalls = 0;
  let guestCalls = 0;
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/auth/csrf")) {
      csrfCalls += 1;
      return json({ csrf_token: "token" });
    }
    guestCalls += 1;
    assert.equal(url, "/api/v1/guest-session");
    assert.equal(options.headers.get("X-CSRF-Token"), "token");
    return json({ status: "ready" });
  };
  await Promise.all([ensureLearner(), ensureLearner(), ensureLearner()]);
  assert.equal(csrfCalls, 1);
  assert.equal(guestCalls, 1);
});

test("expired CSRF token is refreshed and the original request is retried once", async () => {
  let attempts = 0;
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/auth/csrf")) return json({ csrf_token: "renewed" });
    attempts += 1;
    if (attempts === 1) return json({ error: { code: "csrf_invalid" } }, 403);
    assert.equal(options.headers.get("X-CSRF-Token"), "renewed");
    assert.equal(options.body, JSON.stringify({ question: "test" }));
    return json({ answer: "ok" });
  };
  assert.deepEqual(await api("/mentor/messages", {
    method: "POST", body: { question: "test" },
  }), { answer: "ok" });
  assert.equal(attempts, 2);
});

test("course level selects the server's diagnostic gate", async () => {
  const bodies = [];
  globalThis.fetch = async (url, options) => {
    bodies.push(JSON.parse(options.body));
    return json(path);
  };
  for (const level of ["beginner", "intermediate", "advanced"]) {
    await createPath({ directionId: "programming", topic: "Python", level, goal: "Learn" });
  }
  assert.deepEqual(bodies.map((body) => body.diagnostic_level), [null, "normal", "hard"]);
  assert.ok(bodies.every((body) => body.custom_topic === null));
});

test("malformed nested paths and catalog entries are rejected before rendering", async () => {
  globalThis.fetch = async () => json({ ...path, stages: [{ id: "s", title: "S" }] });
  await assert.rejects(getPath("course"), (error) => error.code === "invalid_response");
  globalThis.fetch = async () => json({ directions: [{ id: "python" }] });
  await assert.rejects(getDirections(), (error) => error.code === "invalid_response");
});

test("lesson blocks retain the server's order and require valid typed content", async () => {
  const blocks = [
    { id: "q", type: "text_input", content: { prompt: "Question" } },
    { id: "t", type: "theory", content: { format: "markdown", body: "Explanation" } },
  ];
  globalThis.fetch = async () => json({ id: "lesson", path_id: "course", title: "L", blocks });
  const opened = await startLesson("course", "lesson");
  assert.deepEqual(opened.blocks.map((block) => block.id), ["q", "t"]);
  globalThis.fetch = async () => json({
    id: "lesson", path_id: "course", title: "L",
    blocks: [{ id: "q", type: "multiple_choice", content: { prompt: "Question" } }],
  });
  await assert.rejects(startLesson("course", "lesson"),
    (error) => error.code === "invalid_response");
});

test("diagnostics use unknown answers, explicit completion and a level choice", async () => {
  const requests = [];
  globalThis.fetch = async (url, options) => {
    requests.push({ url, body: options.body && JSON.parse(options.body) });
    if (!url.endsWith("/level-choice")) return json({
      lesson_id: "diagnostic", lesson_number: 1, incorrect_count: 7, warning: null,
      status: url.endsWith("/complete") ? "completed" : "in_progress",
      results: [{ block_id: "question", is_correct: false }],
    });
    return json({ selected_level: "easy", path_id: "new-course" });
  };
  await submitDiagnostic({
    pathId: "course", lessonId: "diagnostic",
    answers: [{ block_id: "question", value: { unknown: true } }],
  });
  await completeDiagnostic("course", "diagnostic");
  const selected = await chooseDiagnosticLevel({
    pathId: "course", lessonId: "diagnostic", level: "easy",
  });
  assert.deepEqual(requests.map((request) => request.url), [
    "/api/v1/learning-paths/course/diagnostics/diagnostic/submissions",
    "/api/v1/learning-paths/course/diagnostics/diagnostic/complete",
    "/api/v1/learning-paths/course/diagnostics/diagnostic/level-choice",
  ]);
  assert.deepEqual(requests[0].body.answers[0].value, { unknown: true });
  assert.deepEqual(requests[2].body, { level: "easy" });
  assert.equal(selected.path_id, "new-course");
});

test("server assessment failures stay failures with a readable message", async () => {
  globalThis.fetch = async () => json({ error: { code: "assessment_unavailable" } }, 503);
  await assert.rejects(api("/lessons/lesson/submissions", { method: "POST", body: {} }),
    (error) => error instanceof ApiError && error.status === 503 &&
      error.message.includes("Ответы остались в форме"));
});

test("Python restores the server's saved code and checks only the addressed exercise", async () => {
  const address = { pathId: "course", lessonId: "lesson", blockId: "practice", diagnostic: true };
  const result = { block_id: "practice", is_correct: false, feedback: "Try again", hint: null };
  globalThis.fetch = async (url, options) => {
    assert.ok(url.startsWith("/api/v1/learning-paths/course/diagnostics/lesson/blocks/practice/"));
    if (url.endsWith("/workspace")) return json({
      widget: { kind: "python", starter_code: "print('initial')", stdin: "" },
      answer: { text: "print('saved')" }, result,
    });
    assert.deepEqual(JSON.parse(options.body), { value: { text: "print('edited')" } });
    return json(result);
  };
  assert.equal((await getWorkspace(address)).answer.text, "print('saved')");
  assert.deepEqual(await checkExercise(address, "print('edited')"), result);
  globalThis.fetch = async () => json({ widget: { kind: "python" } });
  await assert.rejects(getWorkspace(address), (error) => error.code === "invalid_response");
});


test("mentor request includes the originating screen and lesson", async () => {
  const context = { page: "lesson", topic: "Python", path_id: "course", lesson_id: "lesson-1" };
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/auth/csrf")) return json({ csrf_token: "token" });
    assert.equal(url, "/api/v1/mentor/messages");
    assert.deepEqual(JSON.parse(options.body), { question: "Объясни", context });
    return json({ answer: "Ответ" });
  };
  assert.equal(await askMentor("Объясни", context), "Ответ");
});
