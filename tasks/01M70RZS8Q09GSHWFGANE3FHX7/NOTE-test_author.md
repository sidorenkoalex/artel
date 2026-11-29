# Записка test_author — 01M70RZS8Q09GSHWFGANE3FHX7

## Выяснено
- Требование 6: все тесты долгоживущие, в acceptance_tests/ файлов нет (plank-run
  поэтому отвечает «планки нет» — ожидаемо). Два файла:
  - tests/test_01m70rzs8q09gshwfgane3fhx7_mask_formula.py — малый: AC-1..5, 7, 8
    (+ пары требования 4 по указанию Оператора, D1);
  - tests/test_01m70rzs8q09gshwfgane3fhx7_zone_gate.py — средний: AC-6 через
    fsm.cmd_advance, real_git + make_project_repo, no_paths [ci/**]; при отказе
    сверяются состояние in_dev, голова ветки в origin проекта
    (config.PROJECTS/vnesh/origin.git) и refs/artifacts/<id> клона проекта (D2).
- До кода: малый — 40 failed/55 passed (зелёные — AC-4 и проходящие записи AC-7/8,
  и пары AC-5, где старая формула случайно совпадает); средний — состояние
  ci/dev/x красно (отказа нет, задача ушла в verifying), cix/x зелено.
- Стаб (маска в config.is_protected_path + проверка no_paths в targets.check)
  — 97 passed; стаб откачен `git checkout --`, дерево чистое.
- `from orchestrator import checkpoint` первым в чистом интерпретаторе падает
  циклом fixation↔artifact_branch — в среднем файле `fsm` импортируется первым.
- Инвариант 35: в tests/ URL только localhost — url записи `http://localhost/vnesh`.
- preflight: все проверки пройдены.

## Где остановился
Готово. Карта codebase_map не регенерирована: правка docs/ вне права test_author.

## Чего не хватило
Цикл импорта checkpoint и инвариант 35 о URL нашлись только прогоном/preflight.
