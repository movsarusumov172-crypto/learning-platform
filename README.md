# Платформа самообучения с ИИ

Репозиторий команды из трёх разработчиков для универсальной платформы персонального обучения с помощью искусственного интеллекта. Он содержит Frontend на Next.js, Backend на FastAPI с SQLite и AI Engine; запуск и проверки описаны в README Frontend и Backend.

## Структура

- `frontend/` — пользовательское приложение (участник №1).
- `backend/` — API, данные, бизнес-логика и прогресс (участник №2).
- `backend/app/ai_engine/` — внутренний AI Engine (участник №3).
- `docs/` — архитектура, требования, API-контракт и командный процесс.

Формат урока v1.0 утверждён: публичный урок содержит один упорядоченный массив типизированных
`blocks`; правильные ответы и критерии проверки остаются внутренними данными Backend и AI Engine.

## Начало работы

1. Клонируйте репозиторий, созданный владельцем.
2. Прочитайте корневой `AGENTS.md` и документы в `docs/`.
3. Переключитесь на свою ветку: `feature/frontend`, `feature/backend` или `feature/ai-engine`.
4. Прочитайте инструкции `AGENTS.md` своей зоны.
5. Контракт content-driven урока v1.0 утверждён владельцем; согласуйте с затронутыми участниками
   детали интеграций до реализации.
6. Работайте только в своей зоне и отправляйте Pull Request в `dev`.

Полная инструкция — в [`docs/TEAM_WORKFLOW.md`](docs/TEAM_WORKFLOW.md).

## Документы

- [Архитектура](docs/ARCHITECTURE.md)
- [Требования](docs/REQUIREMENTS.md)
- [API-контракт v1.0](docs/API_CONTRACT.md)
- [Контракт содержимого урока v1.0](docs/CONTENT_CONTRACT.md)
- [Командный процесс](docs/TEAM_WORKFLOW.md)
- [Открытые решения и известные расхождения](docs/OPEN_DECISIONS.md)

Локальные правила: [общие](AGENTS.md), [Frontend](frontend/AGENTS.md), [Backend](backend/AGENTS.md), [AI Engine](backend/app/ai_engine/AGENTS.md).
