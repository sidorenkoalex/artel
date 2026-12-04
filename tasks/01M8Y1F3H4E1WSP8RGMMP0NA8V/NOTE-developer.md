# Записка developer

## Выяснено
- Код: orchestrator/manual_check.py (новый), fsm_autogate.acceptance_manual_numbers + `_plank_sources(strict=)`, fsm._approve_acceptance/_approve_merge_gate (импорт внутри функции — цикл через advance_gates.acceptance), artel.py (импорт, `_manual_check_args`, таблица, справка, докстринг). Тесты модулей задачи + help_registry — 61 зелёный.
- Подмену approve_refuses нельзя ставить в TmpRootTest/RealGitSandbox: AC-16 (real_git) и test_ac2 закрытия (DocsSandbox←RealGitSandbox) исполняют настоящую проверку.

## Не сработало
- `ls`, `cat` в шелле нет — python3 -c.

- Приспособление сделано: подмена `approve_refuses` в setUp песочницы файла / фикстуре стенда (enterContext/patcher-списки), merge_outcome_sandbox.MergeOutcomeSandbox, декоратор `new=mock.Mock` на test_ac11 закрытия, manual-check в test_ac2 закрытия. 84 узла перечней зелёные (временный _dev_run.py в docs-каталоге — убрать task-rm).

- plank-run: 4 passed; 40 затронутых файлов tests/ целиком: 665 passed; карта регенерирована; guard ок; _dev_run.py удалён.

## Где остановился
- Итерация 2 (после ANSWER-2, мандат на 36 функций гейта неослабления): код не менялся, карта регенерирована после подтяжки main, 57 тестов модулей зелёные, PLAN снова ready.
- Шаг завершён: PLAN.md status: ready, код незакоммичен (коммитит пульт).

## Чего не хватило
-
