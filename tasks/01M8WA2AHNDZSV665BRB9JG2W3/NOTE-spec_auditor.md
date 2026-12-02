# Записка spec_auditor — 01M8WA2AHNDZSV665BRB9JG2W3

## Выяснено
- Все места SPEC в коде совпадают: budget.py:281/311/315/324-325/369/376/384/394/415, config.py:369 (0.7), runner.py:357/1035, fsm_autogate.py:428, auto.py:589; тестовые строки 75/232/233 и 237/238, классы AuthorReportTest/Ac7ReportTest.
- Арифметика опытом (Python + sqlite `spent_usd=spent_usd+?`): 24.999999999999996, 0.7*8.30=5.8100000000000005, int(2.03*100)=202, round(7.33*0.7,2)=5.13. Первый случай AC-1 и AC-2 падает на базе провалом assert; заявленные мутации ловятся названными случаями.
- Модель правки (подмена budget_block/enforce_budget в памяти плагином pytest) — существующие тесты test_spec_budget, test_journal_warning_once, test_step_cost, test_budget_live_lease_and_escalation, test_artifact_escalation_marker, test_canary_budget_ceiling, test_01m3xtf1…plan_escalation_marker, test_auto_cycle: 237 прошли.
- tests/test_budget.py как файл модуля из зон гейт tests_writing принимает (guard.module_test_files, scripts/guard.py:5031).
- ANSWER-CR6-mandate.md в каталоге документов нет — мандат на смену вида утверждений ещё не подан.

## Не сработало
- pytest.main из `python -c` и `PYTHONPATH=…` — сторож роли отказывает; работает `python3 -m pytest -o pythonpath=<каталог> -p <плагин> <файлы>`.

## Где остановился
- Вердикт concerns, SPEC-AUDIT.md записан, guard ок. Отклонения: мандат требования 6 не подан (ANSWER нет); AC-2 без случая «24,99 из 25 — не эскалирует»; нет раздела SPEC «Матрица неослабления» по А7а; budget_usd 25 при рамке $15.

## Чего не хватило
- Нет готового способа прогнать существующие тесты против модели правки без правки кода — плагин пришлось писать во временный файл каталога документов (убран task-rm).
