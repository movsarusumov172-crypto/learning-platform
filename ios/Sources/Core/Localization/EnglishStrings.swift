/// Английский перевод интерфейса. Ключ — русская строка из кода (`L("...")`), значение —
/// перевод. Форматные метки (`%@`, `%ld`) идут в том же порядке, что и в ключе.
/// Полноту таблицы проверяет `scripts/check_translations.py` в CI.
enum EnglishStrings {
    static let table: [String: String] = [
        // Вкладки и общие слова
        "Главная":
            "Home",
        "Мой маршрут":
            "My path",
        "Настройки":
            "Settings",
        "Загрузка…":
            "Loading…",
        "Точка роста":
            "Tochka Rosta",
        "Не получилось":
            "Something went wrong",
        "Повторить":
            "Try again",
        "Закрыть":
            "Close",
        "Понятно":
            "Got it",
        "Открыть":
            "Open",
        "Отмена":
            "Cancel",

        // Уровни
        "Начинаю с нуля":
            "Starting from scratch",
        "Уже кое-что знаю":
            "I know a little",
        "Хочу углубиться":
            "I want to go deeper",
        "Пойдём от основ, без сложных терминов":
            "We'll start with the basics, no jargon",
        "Закроем пробелы и добавим практику":
            "We'll fill the gaps and add practice",
        "Сосредоточимся на сложных задачах":
            "We'll focus on harder tasks",

        // Статусы уроков
        "Закрыт":
            "Locked",
        "Начать":
            "Start",
        "Продолжить":
            "Continue",
        "Пройден":
            "Completed",

        // Сеть и ошибки
        "Не удалось подготовить запрос %@.":
            "Could not prepare request %@.",
        "ответ не HTTP":
            "the response is not HTTP",
        "Адрес: %@, код %ld.":
            "Address: %@, code %ld.",
        "сервер не отвечает. Проверьте адрес и что сервер запущен.":
            "the server does not respond. Check the address and that the server is running.",
        "сервер не ответил вовремя.":
            "the server did not respond in time.",
        "нет подключения к сети.":
            "no network connection.",
        "iOS не разрешает http для этого адреса, нужен https.":
            "iOS does not allow http for this address, https is required.",
        "Этот курс пока недоступен. Выберите Python из каталога.":
            "This course is not available yet. Choose Python from the catalog.",
        "Проверка ответов временно недоступна. Ваши ответы сохранены.":
            "Answer checking is temporarily unavailable. Your answers are kept.",
        "Гостевая сессия закончилась. Создайте новый курс.":
            "The guest session has ended. Create a new course.",
        "Курс не найден в этой гостевой сессии.":
            "The course was not found in this guest session.",
        "Урок не найден.":
            "Lesson not found.",
        "Этот урок уже пройден.":
            "This lesson is already completed.",
        "Сначала пройдите предыдущий урок.":
            "Complete the previous lesson first.",
        "Сначала откройте урок.":
            "Open the lesson first.",
        "Сервис не смог принять ответы. Проверьте их и попробуйте снова.":
            "The service could not accept the answers. Check them and try again.",
        "Ответьте на все задания перед проверкой.":
            "Answer every task before checking.",
        "Направление больше недоступно. Выберите тему заново.":
            "This direction is no longer available. Choose a topic again.",
        "Сервер не разрешил запрос с этого устройства.":
            "The server did not allow the request from this device.",
        "Хранилище сервера временно недоступно. Повторите чуть позже.":
            "Server storage is temporarily unavailable. Try again a bit later.",
        "Сервер не принял запрос. Обновите приложение или повторите позже.":
            "The server rejected the request. Update the app or try again later.",
        "На сервере произошла ошибка. Повторите чуть позже.":
            "A server error occurred. Try again a bit later.",
        "Сервер не смог выполнить запрос. Повторите чуть позже.":
            "The server could not complete the request. Try again a bit later.",
        "Адрес сервера «%@» не подходит. Нужен адрес вида http://192.168.0.10:8000.":
            "The server address “%@” is not valid. Use an address like http://192.168.0.10:8000.",
        "Не удалось связаться с сервером (%@): %@":
            "Could not reach the server (%@): %@",
        "Сервер ответил ошибкой %ld на запрос %@.":
            "The server returned error %ld for request %@.",
        "Ответ сервера на запрос %@ не соответствует контракту: %@":
            "The server response to %@ does not match the contract: %@",
        "Не удалось сохранить гостевую сессию (%@): курс пропадёт после перезапуска.":
            "Could not save the guest session (%@): the course will be lost after a restart.",
        "Не удалось прочитать демо-данные: %@":
            "Could not read the demo data: %@",
        "нет поля «%@» (%@)":
            "missing field “%@” (%@)",
        "неверный тип данных (%@): %@":
            "wrong data type (%@): %@",
        "неизвестная ошибка разбора":
            "unknown parsing error",
        "корень":
            "root",

        // Демо-режим
        "Урок %@ не найден в демо-пути.":
            "Lesson %@ was not found in the demo path.",
        "Этот урок откроется после предыдущего.":
            "This lesson unlocks after the previous one.",
        "В ответе один и тот же блок указан дважды.":
            "The same block is answered twice.",
        "Блок %@ не принимает ответ.":
            "Block %@ does not take an answer.",
        "Верно.":
            "Correct.",
        "Пока не то.":
            "Not quite yet.",
        "Вернитесь к теории и примеру кода выше.":
            "Go back to the theory and the code example above.",
        "Демо-режим: свободный ответ принят без оценки ИИ.":
            "Demo mode: the free answer is accepted without AI review.",
        "Форма ответа для блока %@ не подходит.":
            "The answer format does not fit block %@.",
        "Все ответы верны. Следующий урок открыт.":
            "All answers are correct. The next lesson is unlocked.",
        "Верно %ld из %ld. Исправьте ответы и проверьте снова.":
            "%ld of %ld correct. Fix your answers and check again.",
        "Демо-путь не найден. Создайте его заново.":
            "The demo path was not found. Create it again.",
        "в приложении нет файла %@.json":
            "the app has no file %@.json",

        // Напоминания
        "Уведомления для приложения выключены. Включите их в системных настройках iOS.":
            "Notifications are turned off for the app. Turn them on in iOS Settings.",
        "Пора заниматься: следующий урок ждёт на маршруте.":
            "Time to study: your next lesson is waiting on your path.",

        // Создание маршрута
        "Укажите цель обучения.":
            "Enter a learning goal.",
        "Укажите тему обучения.":
            "Enter a learning topic.",
        "Собираем маршрут…":
            "Building your path…",
        "Создать маршрут":
            "Create path",
        "Любая":
            "Any",
        "Тема":
            "Topic",
        "Ваш уровень":
            "Your level",
        "Цель обучения":
            "Learning goal",
        "Цель помогает подобрать уроки и их порядок.":
            "The goal helps pick the lessons and their order.",
        "Например, основы шахмат":
            "For example, chess basics",
        "Направление":
            "Direction",
        "Специализация":
            "Specialization",
        "Например, написать небольшую программу":
            "For example, write a small program",

        // Главная
        "ПРОДОЛЖИТЬ ОБУЧЕНИЕ · %@":
            "CONTINUE LEARNING · %@",
        "Пройдено уроков: %ld из %ld":
            "Lessons completed: %ld of %ld",
        "Следующий урок: %@":
            "Next lesson: %@",
        "Открыть маршрут":
            "Open path",
        "Своя тема":
            "Your own topic",
        "Опишите, что хотите изучить":
            "Describe what you want to learn",
        "Своя тема. Опишите, что хотите изучить":
            "Your own topic. Describe what you want to learn",
        "Темы не загрузились":
            "Topics did not load",
        "Чему хотите научиться?":
            "What do you want to learn?",
        "%@, чему хотите научиться?":
            "%@, what do you want to learn?",
        "Выберите тему — соберём маршрут под ваш уровень и цель.":
            "Pick a topic and we'll build a path for your level and goal.",

        // Урок
        "Код на языке %@: %@":
            "Code in %@: %@",
        "Скопировать код":
            "Copy code",
        "Подсказка: %@":
            "Hint: %@",
        "Урок пройден":
            "Lesson completed",
        "Есть над чем поработать":
            "Some things to work on",
        "Результат: %@ из %@":
            "Score: %@ of %@",
        "Подсказки":
            "Hints",
        "К карте пути":
            "Back to the path",
        "Исправить ответы":
            "Fix answers",
        "Открываем урок…":
            "Opening the lesson…",
        "Урок не открылся":
            "The lesson did not open",
        "Исправляем %ld из %ld":
            "Fixing %ld of %ld",
        "Шаг %ld из %ld":
            "Step %ld of %ld",
        "Завершить урок":
            "Finish lesson",
        "Проверить снова":
            "Check again",
        "Проверить":
            "Check",
        "Дальше":
            "Next",
        "Закрыть урок":
            "Close lesson",
        "Предыдущий шаг":
            "Previous step",
        "Выйти из урока?":
            "Leave the lesson?",
        "Введённые ответы не сохранятся. Урок можно открыть снова.":
            "Your answers will not be saved. You can open the lesson again.",
        "Остаться":
            "Stay",
        "Выйти":
            "Leave",
        "Проверяем ответы…":
            "Checking answers…",
        "Напишите решение":
            "Write your solution",

        // Мой маршрут
        "МАРШРУТ ПРОЙДЕН":
            "PATH COMPLETED",
        "Все уроки пройдены":
            "All lessons completed",
        "Новый маршрут":
            "New path",
        "СЛЕДУЮЩИЙ УРОК":
            "NEXT LESSON",
        "Продолжить урок":
            "Continue lesson",
        "Начать урок":
            "Start lesson",
        "Финиш пройден":
            "Finish reached",
        "Финиш":
            "Finish",
        "Цель: %@":
            "Goal: %@",
        "Верных ответов":
            "Correct",
        "Ошибок":
            "Mistakes",
        "Точность":
            "Accuracy",
        "Цифры появятся после первой проверки ответов.":
            "Numbers appear after your first answer check.",
        "Ошибок пока нет — так держать.":
            "No mistakes so far — keep it up.",
        "Стоит повторить: %@":
            "Worth reviewing: %@",
        "Статистика":
            "Statistics",
        "Маршрут ещё собирается. Потяните вниз, чтобы обновить.":
            "The path is still being built. Pull down to refresh.",
        "Не удалось собрать маршрут. Создайте новый на вкладке «Главная».":
            "Could not build the path. Create a new one on the Home tab.",
        "Демо: примерное содержимое, ответы проверяет приложение.":
            "Demo: sample content, answers are checked by the app.",
        "Путь не загрузился":
            "The path did not load",
        "Маршрута пока нет":
            "No path yet",
        "Выберите тему, уровень и цель — маршрут из уроков соберётся под вас.":
            "Choose a topic, level and goal, and a path of lessons will be built for you.",
        "Выбрать тему":
            "Choose a topic",
        "Урок пока закрыт":
            "Lesson locked",
        "Он откроется, когда вы пройдёте предыдущий урок.":
            "It unlocks when you complete the previous lesson.",
        "Этот урок вы уже завершили.":
            "You have already finished this lesson.",
        "Скопировать цель":
            "Copy goal",
        "Создать новый маршрут":
            "Create a new path",
        "Скопировать название":
            "Copy title",
        "Этап: %@":
            "Stage: %@",

        // Для разработчиков
        "Для разработчиков":
            "For developers",
        "Сервер отвечает":
            "The server responds",
        "Адрес %@. Тем в каталоге: %ld.":
            "Address %@. Topics in the catalog: %ld.",
        "Нет связи с сервером":
            "No connection to the server",
        "Источник данных":
            "Data source",
        "Демо: встроенный пример без сервера.":
            "Demo: a built-in example without a server.",
        "Ответы проверяет само приложение, свободные ответы не оцениваются.":
            "The app checks the answers itself; free answers are not graded.",
        "Backend платформы — тот же, что у сайта.":
            "The platform backend is the same one the website uses.",
        "Для разработки: http://127.0.0.1:8000 в симуляторе или адрес Mac в сети.":
            "For development: http://127.0.0.1:8000 in the simulator or the Mac's network address.",
        "Контракт API":
            "API contract",
        "Сервер":
            "Server",
        "Демо":
            "Demo",
        "Проверяем…":
            "Checking…",
        "Проверить соединение":
            "Check connection",

        // Профиль
        "Гость":
            "Guest",
        "Профиль и статистика":
            "Profile and statistics",
        "Профиль":
            "Profile",
        "Пройдено уроков":
            "Lessons completed",
        "%ld из %ld":
            "%ld of %ld",
        "Как к вам обращаться":
            "What should we call you",
        "Имя видно только на этом устройстве.":
            "The name is visible only on this device.",
        "В демо-режиме статистика не ведётся.":
            "Statistics are not kept in demo mode.",
        "Вход через аккаунт появится позже. Пока прогресс привязан к этому устройству.":
            "Account sign-in is coming later. For now, progress is tied to this device.",
        "Имя":
            "Name",
        "Загружаем статистику…":
            "Loading statistics…",
        "Статистика недоступна":
            "Statistics unavailable",
        "Не удалось загрузить. Нажмите, чтобы повторить":
            "Could not load. Tap to try again",

        // Настройки
        "Обучение":
            "Learning",
        "Напоминания":
            "Reminders",
        "Ежедневное уведомление, чтобы не пропускать занятия.":
            "A daily notification so you don't skip a session.",
        "Приложение":
            "App",
        "О приложении":
            "About",
        "Сбросить текущий маршрут?":
            "Reset the current path?",
        "Он исчезнет с вкладки «Мой маршрут». Новый можно создать в любой момент.":
            "It will disappear from the My path tab. You can create a new one at any time.",
        "Сбросить":
            "Reset",
        "Время напоминания":
            "Reminder time",
        "Оформление":
            "Appearance",
        "Сбросить текущий маршрут":
            "Reset current path",
        "Напоминать о занятиях":
            "Remind me to study",
        "Время":
            "Time",
        "Тактильный отклик":
            "Haptic feedback",
        "Версия":
            "Version",
        "Как в системе":
            "System",
        "Светлое":
            "Light",
        "Тёмное":
            "Dark",
        "Язык":
            "Language",
        "Курсы и уроки приходят с сервера на русском языке.":
            "Courses and lessons come from the server in Russian."
    ]
}
