# Frontend · Точка роста

Next.js App Router, React, TypeScript (strict), Tailwind CSS v4. Рабочая ветка: `feature/frontend`.

## Запуск

Сначала из корня репозитория запусти Backend. Гостевая cookie обрабатывается через прокси Frontend, а Backend проверяет origin запросов.

```powershell
$env:LEARNING_FRONTEND_ORIGINS = 'http://127.0.0.1:3000,http://127.0.0.1:3100'
uv run --project backend --locked uvicorn app.main:app --app-dir backend
```

Для AI-проверки открытых заданий нужны `LEARNING_AI_ENABLED=1` и серверный ключ провайдера модели (`TOOKEN_API_KEY` или `VSELLM_API_KEY`). При использовании локального `backend/.env` запусти Uvicorn с `--env-file backend/.env`. Подробности и ограничения текущего режима есть в [README Backend](../backend/README.md).

В другом терминале запусти Frontend:

```powershell
cd frontend
npm ci
$env:LEARNING_API_ORIGIN = 'http://127.0.0.1:8000'
npm run dev
```

Открыть http://127.0.0.1:3000. Node.js 20.9+ (проверено на 24).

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

Каталог загружается с Backend. Для выбора из каталога форма передаёт серверные IDs, для ручного ввода — `custom_topic`. Backend из текущего `dev` открывает четыре встроенных курса, а другие темы генерирует моделью при включённом AI. Если генерация недоступна, UI показывает ответ сервера и предлагает выбрать тему заново.

## Сессия и подключение

Все запросы обучения идут через same-origin `/api/v1`. Для production укажи `LEARNING_API_ORIGIN` при сборке или настрой reverse proxy на том же origin. В `LEARNING_FRONTEND_ORIGINS` добавь фактический URL фронтенда для проверки POST. При HTTPS настрой `LEARNING_SECURE_COOKIE=1` со стороны Backend.

API входа, регистрации и подтверждения почты описан в [`backend/AUTH_API.md`](../backend/AUTH_API.md); формы авторизации к нему пока не подключены. Пароли и коды в локальном хранилище не сохраняются. Для кнопок Google и VK ID можно задать адреса запуска OAuth на стороне Backend: `AUTH_GOOGLE_LOGIN_URL`, `AUTH_GOOGLE_REGISTER_URL`, `AUTH_VK_LOGIN_URL`, `AUTH_VK_REGISTER_URL`. Поддерживаются пути того же сайта и полные HTTPS URL. Сессии и обработка OAuth callback принадлежат Backend.

## Проверки

```powershell
npm run lint
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e
```

Для проверки с реальным Backend запусти его в режиме эталонного курса (без AI), собери фронтенд с `LEARNING_API_ORIGIN` и запусти `$env:RUN_BACKEND_E2E = '1'` перед `npm run test:e2e`. Тест отправляет неверную и исправленную попытки, проходит два урока и проверяет восстановление прогресса после перезагрузки. Можно использовать установленный Edge: `$env:PLAYWRIGHT_CHANNEL = 'msedge'`.
