---
task: 01MA8X880B5T19K614APKS2EEA
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: R22-3. Привязка аудита SPEC к исходным байтам одного снимка

# R22-3. Привязка аудита SPEC к исходным байтам одного снимка

Артель, ревизия №22, CR-2026-12-19-3. Лимит $25, codex-all. При чтении через текстовый режим одинаковый текст с LF, CRLF или CR даёт один вычисленный идентификатор при разных Git-объектах. В журнале аудита оказывается версия, которую не подавали.

## Требуется

Для всех трёх входов SPEC в аудит (готовый документ, возврат из эскалации, повторный аудит) привязать проверенное содержимое и записанный идентификатор к одному и тому же снимку. Использовать точный Git blob SHA исходного SPEC.md, независимо от перевода строк, а не SHA коммита или пересчёт восстановленного текста. Нормализованный текст для действующих правил допустим. Не подменять проверенный вход повторным чтением движущейся головы. При недоступности данных не выдавать фиктивное подтверждение. Сохранить действующие правила ошибок, сигналов, глубины аудита, сверки свежести и отдельный SHA-256 раннего отказа.
Проверить реальные объекты Git с LF, CRLF, CR и без конечного перевода строки, ошибку чтения, замену версии между проверкой и записью. Обеспечить сохранность исходных байтов нетронутого SPEC при выкладке (в том числе резервное чтение) и автокоммите соседнего документа. Доказать различие реальной правки CRLF в LF и отсутствия правки, непригодность старого вердикта после замены байтов и штатный успех для исходного файла. Не переписывать соседние документы.

## Границы и проверка

Пин 2ad8627a7ba9ce31ab957c54721d04a7b965741d, база 4e0f3b6c2a8e04369a7adcab640df477e942623a. Адреса в orchestrator на пине: fsm_advance.py:221–257, fsm.py:2024,2373 (на базе 2036,2385), orchestrator/advance_gates/spec_audit.py:71–89,146–164,235–252, artifact_branch.py:220–225,337–345,1116–1161,1227–1246, gitcmd.py:2095–2122, checkpoint.py:1457–1464. Участки входа совпадают. Исправление ограничено данными SPEC и их сквозной передачей. Не вводить новых проверок или отказов общего гейта, не менять общую политику сохранения комплекта, закреплённые тесты или защищённые файлы. Для коррекции идентификатора и частного пути SPEC без изменения общих условий D1 неприменим. Если понадобится изменение общего условия или общего сохранения, вернуть вопрос Оператору до реализации для отдельной сверки D1. Аналитик определяет критерии, автор тестов и разработчик работают по регламенту, Оператор проверяет на изолированных объектах Git.

Зоны: orchestrator/fsm_advance.py, orchestrator/fsm.py, orchestrator/advance_gates/spec_audit.py, orchestrator/artifact_branch.py, orchestrator/gitcmd.py, orchestrator/checkpoint.py, tests/test_spec_audit_gate.py
Только чтение: tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m4x4wfb01a18x6srs0jf3g2y_audit_freshness.py
Не входит: orchestrator/acceptance.py, orchestrator/advance_gates/acceptance.py, orchestrator/advance_gates/module_code.py, orchestrator/advance_gates/outcome_integrity.py, orchestrator/advance_gates/review.py, orchestrator/advance_gates/scenario_limit.py, orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/test_integrity.py, orchestrator/mr_sync.py, orchestrator/advance_gates/tests_writing.py, orchestrator/advance_gates/zones.py, orchestrator/amend.py, orchestrator/answer.py, orchestrator/appendix_tree.py, orchestrator/brief.py, orchestrator/canary.py, orchestrator/catalog.py, orchestrator/cleanup.py, orchestrator/docs_fetch.py, orchestrator/dry_run.py, orchestrator/epics.py, orchestrator/fsm_autogate.py, orchestrator/fsm_merge_gate.py, orchestrator/knowledge_cards.py, orchestrator/mutation_run.py, orchestrator/plank_run.py, orchestrator/review.py, orchestrator/runner.py, scripts/guard.py
