# Диагностика — ожидания Frontend для Backend

Этот документ описывает запросы существующего интерфейса из PR #28 для последующей интеграции. Это предложение для согласования, а не утверждённое изменение общего контракта. Текущий Backend в dev реализует только запуск и отправку диагностики, причём отправка сразу завершает урок.

## Создание курса и доступ

`POST /api/v1/learning-paths` передаёт `diagnostic_level`: `null` для «Начинаю с нуля» или `easy`, `normal`, `hard` для назначенной диагностики. Нужны сохранение назначения и серверная блокировка запуска обычных уроков до завершения диагностики только для новых курсов с назначенной диагностикой. Существующие курсы и курсы без назначения должны сохранять доступ. При блокировке Frontend распознаёт код ошибки `diagnostic_required`.

## Состояние

`GET /api/v1/learning-paths/{path_id}/diagnostics/state` ожидает JSON с полями `status` (`not_required`, `ready`, `in_progress`, `decision_required`, `completed`), `level` (уровень или null), `completed_lessons` (0–3), `lesson_access` (boolean), `warning` (строка или null), `suggest_lower_level` (boolean), `allowed_levels` (массив `easy`, `normal`, `hard`, `beginner`, `stay`) и `decision_lesson_id` (строка или null). Состояние должно восстанавливаться после обновления страницы и отражать выбор, требующий решения.

## Уроки и попытки

`POST /api/v1/learning-paths/{path_id}/diagnostics` с `{ "level": "normal" }` запускает или возвращает текущий урок. Frontend ожидает публичный урок версии 1.0 с семью интерактивными блоками в массиве `blocks`.

`POST /api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/submissions` принимает `{ "answers": [...] }`, проверяет попытку и оставляет урок открытым для исправлений. Ответ «Не знаю» передаётся как `{ "block_id": "...", "value": { "unknown": true } }` для любого интерактивного блока. Необходимо хранить первоначальные ошибки независимо от последующих исправлений.

`POST /api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/complete` с пустым объектом завершает урок. Оба маршрута возвращают `lesson_id`, `level`, `lesson_number`, `incorrect_count`, `results` с `block_id` и `is_correct`, `warning` (строка или null), `suggest_lower_level` (boolean), `allowed_levels` (массив). После завершения сервер обновляет состояние и открывает следующий шаг. Повторы запросов должны быть безопасны.

## Выбор уровня

При необходимости решения `POST /api/v1/learning-paths/{path_id}/diagnostics/{lesson_id}/level-choice` принимает `{ "level": "stay" }` либо выбранный более низкий уровень или `beginner`. Ответ содержит `selected_level` и `path_id`. Для `stay` ожидается `path_id: null` и продолжение текущей диагностики. При снижении ожидается ID нового связанного курса, чтобы Frontend перешёл к его диагностике или карте для `beginner`.

Предупреждения, доступные варианты и переходы определяет Backend. Следует согласовать точные правила сохранения попыток, восстановления ответов и повторов, а также сверить реализацию с `frontend/src/lib/learning-api.ts` и `frontend/tests/diagnostic.spec.ts`. Тест использует заглушки и сам по себе не подтверждает работу с сервером.
