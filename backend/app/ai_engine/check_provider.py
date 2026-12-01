"""Run four paid model requests using credentials from the environment."""

import asyncio

from engine import TookenProvider, evaluate_answer, generate_course, generate_hint


async def main() -> None:
    provider = TookenProvider.from_environment()
    course = await generate_course(
        provider, topic="Python", goal="Научиться выводить текст", level="beginner"
    )
    print(f"Курс: {course['title']}; этапов: {len(course['stages'])}")
    correct = await evaluate_answer(
        provider,
        question="Что делает print('Привет')?",
        answer="Выводит Привет на экран",
        criteria="Ответ должен объяснять вывод текста Привет на экран.",
    )
    print(f"Ответ оценён как правильный: {correct}")
    hint = await generate_hint(
        provider,
        question="Что делает print('Привет')?",
        answer="Не знаю",
    )
    print(f"Подсказка: {hint}")


if __name__ == "__main__":
    asyncio.run(main())
