export type Topic = { id:string; title:string; description:string; icon:string; lessons:string[] };
export const catalog:Topic[] = [
 {id:'python',title:'Python',description:'Программирование с нуля',icon:'code',lessons:['Основы Python','Переменные и типы','Функции','Классы и объекты','Исключения']},
 {id:'english',title:'Английский язык',description:'Общение и путешествия',icon:'language',lessons:['Знакомство','Повседневные фразы','Вопросы','Путешествия','Разговорная практика']},
 {id:'ai',title:'Нейросети',description:'Инструменты и идеи',icon:'ai',lessons:['Что такое нейросети','Первые запросы','Работа с текстом','Генерация изображений','Практический проект']},
 {id:'exam',title:'Подготовка к экзамену',description:'Уверенно к цели',icon:'book',lessons:['План подготовки','Работа с материалом','Повторение','Решение задач','Проверка знаний']},
];
export const defaultTopic=catalog[0];
export function makeTopic(title:string):Topic {return {id:`custom-${Date.now()}`,title,description:'Персональный маршрут',icon:'book',lessons:['Знакомство с темой','Основные понятия','Практика','Применение знаний','Итоговое повторение']};}
export function lessonBody(topic:Topic,lesson:string) {return `# ${lesson}\n\nИзучим тему **${topic.title}** шаг за шагом. Начни с основных понятий, затем попробуй применить их на практике.\n\n## Главное\n\nРазбей сложную задачу на небольшие части. Записывай новые понятия и проверяй себя на примерах.\n\n| Шаг | Что сделать |\n| --- | --- |\n| 1 | Познакомиться с понятием |\n| 2 | Разобрать пример |\n| 3 | Применить самостоятельно |\n\n${topic.id==='python'?'```python\nname = "Точка роста"\nprint(name)\n```':'Например, начни с простого вопроса и объясни ответ своими словами.'}\n\nФормула прогресса: $\\frac{\\text{пройдено}}{\\text{всего}} \\times 100\\%$.`;}
