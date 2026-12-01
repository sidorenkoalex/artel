---
task: 01M8Q3Y2VWRMR3QRSP3RKVEBE4
type: review
author_role: reviewer
status: changes_requested
iteration: 1
schema_version: 5
---

# REVIEW: перечень задачи по тестовым функциям — сумма функции, сверка, amend-tests по функциям

## Фаза A — план
- Таблица покрытия полна: требования 1–9 сопоставлены шагам 1–5, у каждого шага есть проверяемый результат.
- Шаги размера MR, без микроопераций. Подход (второй перечень рядом с перечнем файлов, тот же узел сверки, те же пути записи) согласуется с архитектурой; закрытые функции требования 8 сохраняют имена и сигнатуры, новые параметры `_amend_plank_only`/`_amend_with_long_lived` только ключевые.
- «Влияние на систему» сходится с diff: тронуты `scripts/guard.py`, `advance_gates/acceptance.py`, `advance_gates/tests_writing.py`, `amend.py`, удалены два файла `docs/deferred/`, карта регенерирована. Путь отката описан.
- Риск «пустой перечень файлов + непустой перечень функций → `amend-tests` обнуляет перечень функций» назван в PLAN и следует букве требования 6; по SPEC это вопрос Т6, замечанием не ставлю.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_tests_writing_manifest_gate`: оба перечня одним `commit_files`, область — `repo_context.is_artel`, в деталь журнала дописано «, N функций». |
| 2 | OK | `guard.long_lived_function_digests`: деление по `\n`, диапазон от первого декоратора до `end_lineno`, одиночный `\r` и неразбор — отказ с путём до записи. |
| 3 | Не так | Сумма и отбор функций (`_collect_qualified_test_functions`) верны. Строгий разбор отклоняет идентификаторы, которые пишет сама запись перечня, — R1-F1. |
| 4 | OK | `long_lived_functions_manifest`: чтение из дерева лока, три ответа, область — признак артели. |
| 5 | OK | `_functions_detail` стоит вне `if digests:`; обе причины собираются через «; »; тексты сверки файлов прежние. |
| 6 | OK | Обе формы и обе ветки в каждой: файлы `_lock_functions`, `_refuse_foreign_functions_file`, `own_rels`; разбор по байтам до коммита кодовой ветки и до `_push_code_head`; `_functions_note`. |
| 7 | OK | Других путей записи нет, `_acceptance_lock_refuses` не тронут. |
| 8 | OK | Перечисленные имена и сигнатуры прежние, `long_lived_manifest` не тронут. |
| 9 | OK | Два файла удалены; приложение к PLAN применяется (`git apply --check`). Ссылки в `docs/roadmap.md` и ADR-0033 по SPEC вне задачи. |

## Замечания

- **major** — `scripts/guard.py`, `_FUNCTIONS_MANIFEST_LINE` (регулярка разбора, имя сегмента `[A-Za-z_]\w*`) против `long_lived_function_digests` и `render_long_lived_functions_manifest`.
  - **Суть.** Запись перечня кладёт любое имя класса или функции, допустимое в Python, а строгий разбор принимает только имена, начинающиеся с ASCII-буквы или `_`. Перечень, записанный самим пультом, пульт же объявляет испорченным.
  - **Проверено.** Класс `Проверка` с методом `test_x`: `long_lived_function_digests` возвращает `{'tests/test_a_b.py::Проверка::test_x': …}`, а `parse_long_lived_functions_manifest(render_…(d))` возвращает `(None, 'строка 1 перечня функций не по формату …')`.
  - **Последствие.** Задача артели, у которой в долгоживущем файле есть класс с кириллическим (или другим не-ASCII) именем, проходит выход из `tests_writing`. Перечень функций записывается в лок. Дальше каждый из пяти рубежей отказывает «сверка невозможна» (`_functions_detail`). `amend-tests` в обеих формах отказывает «перечень функций лока испорчен» (`_lock_functions`). Штатного выхода нет: задача заклинена до ручной правки лока. Кодовая база русскоязычная; кириллица в именах тестов уже есть (`tests/test_analyst_role.py:291`).
  - **Что сделать.** Согласовать формат записи и разбора. Вариант 1: имя сегмента — идентификатор Python (`[^\W\d]\w*` либо проверка `str.isidentifier()` по сегментам после `split("::")`). Вариант 2: проверять на записи — тогда выход из `tests_writing` и `amend-tests` отказывают с путём до записи, а не после. Нужен сторож в `tests/` (новый файл разработчика или правка долгоживущего через `amend-tests`): круговой тест «запись → разбор» на имени класса не из ASCII.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | fixed | scripts/guard.py `_FUNCTIONS_MANIFEST_LINE` | Разбор перечня функций отклоняет не-ASCII идентификаторы, которые пишет `render_long_lived_functions_manifest`. | Задача с классом вроде `Проверка` в долгоживущем файле заклинивается: все рубежи дают «сверка невозможна», `amend-tests` отказывает «перечень испорчен». | Согласовать регулярку с идентификаторами Python (`[^\W\d]\w*` / `isidentifier`) либо отказывать на записи. Добавить сторож «запись → разбор» в `tests/`. Разработчик (итерация 2): регулярка разбирает `<sha>  <путь>::<остаток>`, остаток — 1–2 сегмента по `::`, каждый проверяется `str.isidentifier()`; сторож `tests/test_guard_functions_manifest.py` (круговой тест на `Проверка`/`test_ё`/`test_функция` и отказ на `1Класс`, `Класс-x`, пустом сегменте). |

## Вердикт
changes_requested — исправить R1-F1. Остальные требования реализованы, тесты задачи зелёные.

## Проверено исполнением
- `python3 -m pytest tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_function_digests.py -p no:cacheprovider -q` — 20 passed.
- `python3 -m pytest tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py -p no:cacheprovider -q -x` — 19 passed (126 с).
- `python3 -m pytest tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py -p no:cacheprovider -q` — 16 passed (134 с).
- `artel.py plank-run 01M8Q3Y2VWRMR3QRSP3RKVEBE4` — отказ «планки нет: … нет файлов test_*.py». Все AC в долгоживущих файлах `tests/`, они прогнаны выше.
- Приложение PLAN (`docs/adr/README.md`) через `git apply --check -v -` — «Checking patch docs/adr/README.md...», код 0.
- Свежесть карты: `scripts.codebase_map.build_modules` + `render` в памяти, без записи файла, сравнение с `docs/codebase-map.md` без строк `built_at_sha` — совпадает.
- R1-F1: `python3 -c` с классом `Проверка` — `long_lived_function_digests` даёт идентификатор, `parse_long_lived_functions_manifest` на выводе `render_…` возвращает `(None, …)`.
- `grep` ссылок на удалённые `docs/deferred/long-lived-ownership-by-manifest*`. Остались `docs/roadmap.md:140`, `docs/adr/0033-test-suite-rules.md:5,86` (вне задачи по SPEC «Не входит») и `docs/adr/README.md:91` (закрывается приложением). Тестов, проверяющих эти ссылки, нет.

## Предложения системе
- `ls` в песочнице роли недоступен (`command not found`), хотя роли им пользуются по привычке. Стоит указать это в миссии шага.
