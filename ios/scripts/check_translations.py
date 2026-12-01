"""Проверяет, что у каждой строки интерфейса есть английский перевод.

Строки интерфейса пишутся по-русски и проходят через `L("...")`; их перевод лежит в
`Sources/Core/Localization/EnglishStrings.swift`. Скрипт находит все ключи `L("...")` в
исходниках и падает, если какого-то нет в таблице или в таблице есть лишние ключи.

Запуск из папки `ios`: `python3 scripts/check_translations.py`.
"""

import pathlib
import re
import sys

SOURCES = pathlib.Path(__file__).resolve().parent.parent / "Sources"
TABLE_FILE = SOURCES / "Core" / "Localization" / "EnglishStrings.swift"
USAGE = re.compile(r'\bL\(\s*"((?:[^"\\]|\\.)*)"')
TABLE_ENTRY = re.compile(r'^\s*"((?:[^"\\]|\\.)*)":\s*"(?:[^"\\]|\\.)*",?\s*$', re.MULTILINE)


def used_keys() -> set[str]:
    keys = set()
    for path in SOURCES.rglob("*.swift"):
        if path == TABLE_FILE:
            continue
        keys.update(USAGE.findall(path.read_text(encoding="utf-8")))
    return keys


def table_keys() -> list[str]:
    return TABLE_ENTRY.findall(TABLE_FILE.read_text(encoding="utf-8"))


def main() -> int:
    # В консоли Windows по умолчанию не UTF-8, а сообщения русские.
    sys.stdout.reconfigure(encoding="utf-8")
    used = used_keys()
    table = table_keys()
    duplicates = sorted({key for key in table if table.count(key) > 1})
    missing = sorted(used - set(table))
    unused = sorted(set(table) - used)

    for key in missing:
        print(f"Нет английского перевода: {key}")
    for key in unused:
        print(f"Перевод не используется: {key}")
    for key in duplicates:
        print(f"Ключ в таблице дважды: {key}")

    if missing or unused or duplicates:
        return 1
    print(f"Переводы на месте: {len(used)} строк.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
