"""Счётчик чтений цвета CI main для ручной проверки AC-6.

Подключаемый модуль pytest: в `pytest_configure` подменяет
`orchestrator.merge_ci.read_colour` функцией, которая дописывает строку
(sha) в файл из переменной окружения `MERGE_CI_READ_COUNT_FILE` и затем
зовёт прежнюю функцию. Критерий выполнен, если все файлы перечня AC-6
зелёные, а файл счётчика пуст.

Запуск (проверяющий копирует модуль во временный каталог):

    PYTHONPATH=<каталог> MERGE_CI_READ_COUNT_FILE=<файл> timeout 3600 \\
        python -m pytest -p merge_ci_read_counter -p no:xdist \\
        -p no:cacheprovider <38 файлов перечня AC-6>

в своей группе процессов на копии ветки, без `ARTEL_ROLE`.
"""
import os


def pytest_configure(config):
    path = os.environ.get("MERGE_CI_READ_COUNT_FILE")
    if not path:
        raise RuntimeError("MERGE_CI_READ_COUNT_FILE не задан — счётчик "
                           "чтений писать некуда")
    open(path, "a", encoding="utf-8").close()
    from orchestrator import merge_ci

    previous = merge_ci.read_colour

    def counted(sha, *args, **kwargs):
        with open(path, "a", encoding="utf-8") as out:
            out.write(f"{sha}\n")
        return previous(sha, *args, **kwargs)

    merge_ci.read_colour = counted
