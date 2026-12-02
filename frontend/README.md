# Frontend · Точка роста

Next.js App Router, React, TypeScript (strict), Tailwind CSS v4. Рабочая ветка: `feature/frontend`.

## Запуск

Сначала из корня репозитория запусти Backend. Гостевая cookie обрабатывается через прокси Frontend, а Backend проверяет origin запросов.

```powershell
$env:LEARNING_FRONTEND_ORIGINS = @(
  'http://127.0.0.1:3000', 'http://localhost:3000',
  'http://127.0.0.1:3100', 'http://localhost:3100'
) -join ','
uv run --project backend --locked uvicorn app.main:app --app-dir backend
```

Для AI-проверки открытых заданий нужны серверный `TOOKEN_API_KEY` и `LEARNING_AI_ENABLED=1`. При использовании локального `backend/.env` запусти Uvicorn с `--env-file backend/.env`. Подробности и ограничения текущего режима есть в [README Backend](../backend/README.md).

В другом терминале запусти Frontend:

```powershell
cd frontend
npm ci
$env:LEARNING_API_ORIGIN = 'http://127.0.0.1:8000'
npm run dev
```

Открыть http://127.0.0.1:3000. Node.js 20.9+ (проверено на 24).

`localhost` и `127.0.0.1` — разные origin, даже если ведут на один компьютер.
Для запуска на другом порту добавь оба точных адреса в `LEARNING_FRONTEND_ORIGINS`
перед запуском Backend. Например, для локальной сборки на порту 3101:

```powershell
$env:LEARNING_FRONTEND_ORIGINS = 'http://127.0.0.1:3101,http://localhost:3101'
```

Если адрес не разрешён, создание курса вернёт `403 origin_not_allowed`.
После изменения переменной перезапусти Backend и нажми «Попробовать ещё раз» во Frontend.

## Готово

- `/` — адаптивная главная, выбор направлений и вход в произвольную тему.
- `/onboarding` — четыре универсальных шага: направление, тема, уровень и цель. Валидация, возврат назад, локальное сохранение пожеланий, восстановление сохранённого черновика и сообщение при недоступном хранилище. Сохранение выполняется явно на последнем шаге.
- После сохранения пожеланий можно сформировать курс через Backend. Кнопка «Попробовать курс» открывает первый доступный урок.
- `/courses/[pathId]` и `/courses/[pathId]/lessons/[lessonId]` — карта курса и уроки. Сервер проверяет ответы, возвращает подсказки, открывает следующий урок и хранит гостевой прогресс. Для восстановления нужен тот же браузер с гостевой cookie и адрес курса.
- `/auth/login`, `/auth/register` и `/auth/verify` — экраны входа, регистрации после формирования курса и подтверждения почты. Панда закрывает глаза лапами, пока поле пароля в фокусе.
- Реестр пяти компонентов v1.0: theory, code, multiple_choice, text_input, practice. Сохраняет порядок blocks, собирает ответы по block_id, поддерживает disabled/empty и запасной вывод для неизвестного типа. Markdown не исполняет HTML, код отображается текстом.
- Общие компоненты, цветовые токены, адаптивность, клавиатурный фокус, reduced motion, loading/error/404.

## Архитектура

`src/app/` — маршруты; `src/components/ui.tsx` — общие элементы; `src/components/onboarding/` — форма; `src/components/lesson/` — registry и renderer; `src/lib/lesson-content.ts` — только публичные типы из утверждённого CONTENT_CONTRACT v1.0; `src/lib/onboarding.ts` — локальные данные представления и черновика.

Каталог загружается с Backend. Форма передаёт серверные IDs либо `custom_topic` при ручном
вводе. Для четырёх направлений есть отдельные программы трёх уровней, по десять уроков.
Диагностика дополнительно учитывает выбранную сложность. Произвольные темы генерирует AI;
при недоступной генерации интерфейс показывает ошибку и позволяет выбрать тему заново.

## Сессия и подключение

Все запросы обучения идут через same-origin `/api/v1`. Для production укажи `LEARNING_API_ORIGIN` при сборке или настрой reverse proxy на том же origin. В `LEARNING_FRONTEND_ORIGINS` добавь фактический URL фронтенда для проверки POST. При HTTPS настрой `LEARNING_SECURE_COOKIE=1` со стороны Backend.

Формы входа, регистрации и подтверждения почты используют Backend API с CSRF-защитой. Для регистрации необходима настроенная серверная доставка писем; пароли и коды в локальном хранилище не сохраняются. Для кнопок Google и VK ID можно задать адреса запуска OAuth на стороне Backend: `AUTH_GOOGLE_LOGIN_URL`, `AUTH_GOOGLE_REGISTER_URL`, `AUTH_VK_LOGIN_URL`, `AUTH_VK_REGISTER_URL`. Поддерживаются пути того же сайта и полные HTTPS URL. Сессии и обработка OAuth callback принадлежат Backend.

## Проверки

```powershell
npm run lint
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e
```

Для проверки с реальным Backend включи `LEARNING_AI_ENABLED=1` и настрой серверный провайдер.
Собери фронтенд с `LEARNING_API_ORIGIN`, затем задай `$env:RUN_BACKEND_E2E = '1'` перед
`npm run test:e2e`. Тест отправляет неверную и исправленную попытки, проходит два урока
нового каталога и проверяет восстановление прогресса. Это реальные платные вызовы AI.
Можно использовать установленный Edge: `$env:PLAYWRIGHT_CHANNEL = 'msedge'`.

Прокси Next.js ждёт ответ Backend до 240 секунд: семь последовательных AI-проверок могут
превысить стандартные 30 секунд. Если перед сайтом есть другой reverse proxy, его таймаут
тоже должен позволять дождаться проверки. При сбое введённые ответы остаются в форме.
