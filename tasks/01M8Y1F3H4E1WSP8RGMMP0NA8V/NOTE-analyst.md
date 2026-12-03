# Записка analyst — 01M8Y1F3H4E1WSP8RGMMP0NA8V

## Выяснено
- Шаг 4 (тот же возврат со spec_gate, решения 1–4). Р2, Р3, Р4 уже в SPEC (прошлый шаг сохранил). Осталось Р1 — перечень краснеющих тестов.
- `_sim/` прошлого шага не сохранился (каталог документов пересобран из ссылки). Написан заново: `_sim/sitecustomize.py` (импорт-хук на модуль `*.fsm`, оборачивает `_approve_acceptance`/`_approve_merge_gate` правилом №1.1 + Р3 + Р4, худший случай; лог `_sim/refusals.log` с PYTEST_CURRENT_TEST), `_sim/shards.py <tag> <N> <sim> [файлы]` — параллельные pytest по пачкам относительных путей; `--junitxml=` только слитно (иначе сторож conftest принимает путь за позиционный).
- Смоук: test_ci_status_kind_gate — 2 красных «empty», как у аудита.

## Не сработало
- `ls`, `cat`, `ps` в Bash недоступны; читать файлы — Read/python3.

## Где остановился
- Шаг 5: `_sim/` снова пропал (кроме refusals.log — там уже full_suite_lock::test_ac9, вне списка аудита). Переписан: `_sim/simplug.py` (pytest-плагин `-p simplug`, env SIM=1, SIMLOG), `_sim/shards.py <tag> <N> <sim> [файлы]` (junit `_sim/<tag>-<i>.xml`). Смоук ок.
- Полный прогон с моделью: `shards.py sim 10 1` запущен. Дальше — кандидатов на базе (`shards.py base N 0 <файлы>`), перечень в SPEC.

## Чего не хватило
- —
