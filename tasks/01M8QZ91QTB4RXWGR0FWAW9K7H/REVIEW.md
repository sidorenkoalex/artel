---
task: 01M8QZ91QTB4RXWGR0FWAW9K7H
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: тесты предела полного прогона берут запись пульта из песочницы

## Фаза A: план
- Таблица покрытия PLAN закрывает требования 1–7; один шаг — правка двух файлов тестов размером в один MR (около 30 строк диффа). Для такого объёма это уместно.
- Подход (`TARGETS_SOURCE` уровня модуля, `setUp` читает глобал в момент вызова, `test_ac18` подменяет его через `mock.patch.object`) совпадает с требованиями 2–3 SPEC и не расходится с конвенциями.
- «Влияние на систему» сходится с диффом: тронуты только два файла тестов и карта. Код пульта не менялся. Путь отката — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `tests/test_full_suite_profile_timeout.py:17` — `"targets:\n" + artel_target_entry()`. Утверждения, тексты и строки «Ловит мутацию» не тронуты (в диффе меняется только строка `:26`). |
| 2 | OK | `:26` — `original = TARGETS_SOURCE` в момент вызова, то есть глобал модуля, а не копия. Подмена `mock.patch.object(module, "TARGETS_SOURCE")` до него доходит. Вырезание `full_suite_timeout_sec` и подстановка `config.TARGETS` сохранены (`:28-33`). |
| 3 | OK | `test_ac18` берёт `module.TARGETS_SOURCE` и строит два варианта, второй с `      full_suite_timeout_sec: 1500` после `    test_profile:`. Каждый вариант доставляется подменой `TARGETS_SOURCE`. `assertIn("    test_profile:\n")` и `assertTrue(result.wasSuccessful())` сохранены. |
| 4 | OK | grep по обоим файлам: нет ни `ROOT`, ни `Path(__file__)…targets.yaml`, ни `config.TARGETS.read_text`. Это подтверждено и AC-2 под аудит-хуком. |
| 5 | OK | Имена `ProfileTimeoutAcceptanceTest` и `test_ac18_profile_timeout_tests_pass_with_and_without_field` не изменились. |
| 6 | OK | В диффе только `tests/` и сгенерированная карта. |
| 7 | OK | Долгоживущий файл `tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py` (test_author, стиль pytest) разработчик не правил. |

Сверка с мандатом ANSWER-1: в обоих файлах удалены только строки источника и канала доставки (чтение `targets.yaml` и временный каталог с подменой `config.TARGETS` в `test_ac18`), а также неиспользуемые теперь импорты `tempfile`, `Path` и `config`. Ни одного утверждения не удалено и не ослаблено. Сужение данных под неизменным утверждением: запись песочницы вместо боевой — это ровно то, что разрешает мандат (матрица, строка 1). Тесты по-прежнему проверяют значения 1500 и отказы `0`, `-1`, `"1500"`, `1.5`, `true` (AC-3 и AC-4 зелёные, см. ниже).

## Замечания

Блокирующих и мажорных нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_full_suite_profile_timeout.py tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py` — 13 passed, 5 subtests passed.
- `artel.py plank-run 01M8QZ91QTB4RXWGR0FWAW9K7H` — отказ «планки нет: в refs/artifacts нет test_*.py». Критерии задачи держит только долгоживущий файл `tests/`, и он прогнан выше.
- Временная мутация 1: в `setUp` вернул `original = config.TARGETS.read_text(...)`. Долгоживущий файл задачи покраснел, 3 failed: AC-1[component], AC-2, AC-5. Код возвращён `git checkout`.
- Временная мутация 2: в `test_ac18` вернул чтение `Path(__file__)…/"targets.yaml"`. Покраснел AC-2 (1 failed), то есть то, что AC-1 не ловит, ловит именно хук. Код возвращён.
- `python3 scripts/codebase_map.py`: после регенерации отличается только строка `built_at_sha` (0 содержательных строк), значит карта свежа. Файл возвращён. `git status` после всех проверок чистый.

## Предложения системе
- `tests/test_invariants.py:2340`: обоснование исключения линта для `test_ac18` («работает с настоящей записью артели в targets.yaml») после мержа станет неверным. Правка текста или снятие исключения — за Оператором; это уже записано в PLAN, здесь подтверждаю.
- `plank-run` на задаче без планки в `acceptance_tests/` (все критерии в долгоживущем файле `tests/`) отвечает отказом. Миссия ревью при этом требует прогнать планку. Стоило бы в брифе сказать, что для такой задачи планка — это долгоживущий файл.
