# Записка spec_auditor (аудит 5, spec_sha 6b61b5ed)

## Выяснено
- Адреса фактов ТЗ/SPEC на 182b6161 верны (fsm_autogate 137/150/161/176/284/388, fsm 1718/1724/1758/1775/1969-1971, verify 41/67/159/189, lease 145/383, runner 1369, answer 290, artel 875/2638/2686/2795, guard 802, pull 651, merge_closing 169/507/520, fixtures 65).
- Стенд закрытия зовёт approve в процессе (`MergeSandbox.cli` -> artel.main), подмена атрибута в песочнице действует.
- НОВОЕ: test_ac11_unreadable_docs_ref_refuses (перечень 2) — в том же классе ArtelMergeTest, что test_ac2; ссылки документов нет/дерево не читается -> способ «планка/SPEC стенда» невозможен, нужна подмена; но требование 5 запрещает менять «прочие функции этого файла» (setUp/make_task MergeSandbox), а подмена в tests/sandbox.py накрыла бы test_ac2 (запрет требования 7). Противоречие треб. 5 и 7.
- Гейт «красные до кода» — по записи (тестовой функции), tests_writing.py:1365-1380; AC-17 (а) отдельной функцией прошла бы на базе -> отказ.
- `_check_failure_kind` (tests_writing.py:1087-1104) требует assert-провал; тесты test_fsm.py/test_artel.py без первой строки find_spec упадут ModuleNotFoundError/AttributeError.

## Где остановился
- SPEC-AUDIT.md готов: verdict concerns, status ready, guard ок. Отклонения: 1) треб.5 vs треб.7 по test_ac11 в ArtelMergeTest; 2) AC-17 — гейт по записи, (а)+(б) одной функцией; 3) первая строка find_spec не распространена на тесты test_fsm.py/test_artel.py; 4) AC-22(а) файловый уровень vs test_ac2.

## Чего не хватило
- Правило per-record гейта красноты — в criterion_findings, не в skills.
