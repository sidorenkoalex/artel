# Записка spec_auditor — 01M91M3VG02BM68M0GAKXF13RT

## Выяснено
- AC-1 исполним на коде базы (опыт: `_MultitargetTmpRootTest` + `fake_git_config` + маркер PLAN.md в `artifact_branch.docs_dir`): 1 попытка на шаг, задача остаётся `in_dev`, `total_spent` = 2101.0, две записи «программа: порог расхода», 2 оповещения `budget.program_spend`, вывод содержит «расхода программы». Без маркера PLAN — 3 попытки.
- `tests/test_multitarget.py:170` `TmpRootTest = _MultitargetTmpRootTest` — `ProgramSpendTest` уже на местной песочнице.
- `spend` в `tests/test_multitarget_invariants.py` после правки класса НЕ становится неиспользуемым (новая функция зовёт `spend.charge_step`), а требование 6 велит снять его.
- В SPEC нет раздела «## Матрица неослабления» (ADR-0033 А7а требует перечня функций под мандат там).
- AC-3 пишет разработчик; на выходе `tests_writing` трассируемость (`scripts/guard.py:3563`) требует тест или пометку — SPEC канал не называет.
- Имя ADR-0033 в «Материалах» SPEC неверно: файл `docs/adr/0033-test-suite-rules.md`.

## Не сработало
- Запись во /tmp запрещена — опыт лежал временным файлом в каталоге документов (убран task-rm).

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- Скил test-authoring не говорит, как автор тестов отмечает критерий, тест которого по А7а пишет разработчик.
