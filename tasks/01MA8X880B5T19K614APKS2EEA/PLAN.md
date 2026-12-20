---
task: 01MA8X880B5T19K614APKS2EEA
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Привязка аудита SPEC к исходным байтам одного снимка

## Подход

Выбранный SPEC читается один раз исходными байтами. Неизменяемый SpecSnapshot передаётся через проверку входа до записи журнала; нормализованный текст для прежних правил и Git blob SHA получаются из этого снимка. Выкладка и сравнения SPEC с головой и baseline используют исходные байты. Политика остальных документов, конфликтов, допуска и свежести сохранена.

Реализация: orchestrator/gitcmd.py:2095 и orchestrator/artifact_branch.py:228 — байтовое чтение выбранного Git blob; orchestrator/advance_gates/spec_audit.py:73 — снимок, :158 — запись входа; orchestrator/fsm.py:1455 и orchestrator/fsm_advance.py:217 — доставка проверенного снимка. orchestrator/artifact_branch.py:1124 сохраняет SPEC в основной и резервной выкладке; orchestrator/checkpoint.py:1408 объединяет байтовое сравнение SPEC с baseline и головой. Сдача SPEC Оператора вне аудита сохраняет прежнее чтение.

## Шаги

1. Добавить байтовое чтение Git и снимок SPEC; передать его через три входа аудита и исправить резервное определение blob SHA.
2. Сохранить байты SPEC при основной/резервной выкладке и сравнениях автокоммита, защиты новой головы и выбора двух копий.
3. Выполнить закреплённые AC-1/AC-2 штатным plank-run и тесты затронутых модулей; обновить карту, проверить артефакт guard и сдать ready.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1: три входа, один снимок | 1, 3 |
| 2: точный blob исходных байтов | 1, 3 |
| 3: недоступность и прежние отказы | 1, 3 |
| 4: выкладка, baseline, две копии | 2, 3 |
| 5: отсутствие правки и смена CRLF на LF | 1, 2, 3 |
| 6: настоящие Git-объекты, гонка, ошибка чтения | 3 |

## Влияние на систему

Прежнее правило: проверка и журнал используют текст, а исходные переводы строк теряются. Новое: тот же текст правил выводится из исходных байтов, которые определяют идентификатор. Для analyst и spec_auditor маршрут сдачи и проверки документов не меняется; instructions conventions-core «Артефакты» и coding-standards «Тесты» из брифа согласуются с сохранением исходных документов и использованием закреплённой планки. Тексты отказов, SHA-256 ранней диагностики, сигналы, глубина, свежесть и приоритет двух реальных правок остаются прежними. Сверка — исторические тесты аудита и раннего отказа, тесты каталога документов, AC-1/AC-2.

Новые постоянные тесты не добавляются: все заказанные байтовые свойства уже закреплены двумя методами test_author в tests/test_spec_audit_gate.py::EscalationReturnEntryTest. Дополнительных правок тестов и их помощников нет. Откат — отмена производственного diff и регенерация карты. Защищённые пути, общие правила гейтов и лимиты не меняются.

## Риски

Байтовый путь должен охватить резервное чтение и оба сравнения baseline/головы; частичная коррекция теряет новую версию SPEC или создаёт ложный конфликт. Соседние документы сохраняют прежнюю обработку.

## Предложения системе

- `plank-run 01MA8X880B5T19K614APKS2EEA` отказал до pytest: в закреплённой ссылке нет `acceptance_tests/test_*.py`, хотя заказанные AC находятся в долгоживущем модуле tests/test_spec_audit_gate.py. В orchestrator/plank_run.py подтверждён штатный маршрут с явным аргументом tests/test_spec_audit_gate.py; нужен этот пример в тексте отказа, чтобы не воспринимать отсутствие разовых файлов как отсутствие планки.

## Проверки

Исходный HEAD шага: `779dc7fea33c81ce76ddee8d593924fd341b89f1`; база из SPEC: `4e0f3b6c2a8e04369a7adcab640df477e942623a`. Изменения оставлены незакоммиченными для штатного автокоммита. SHA-256 окончательного `git diff --binary -- orchestrator docs/codebase-map.md`: `7c1bac614d662a25306e175ac73172a9185c02bba07ee0b7e5ed3566a216c921`.

- `python3 -m pytest tests/test_spec_audit_gate.py tests/test_spec_zone_decision.py tests/test_docs_dir_layout.py -p no:cacheprovider -p timeout -o timeout=120` — 169 passed, 116.78 с. AC-1/AC-2 используют настоящие изолированные Git-объекты, ошибки чтения и управляемую гонку. Соседние документы, конфликты и SHA-256 ранней диагностики проверены существующим покрытием.
- `python3 -m pytest tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::ShaBindingTest tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest tests/test_01m4x4wfb01a18x6srs0jf3g2y_audit_freshness.py -p no:cacheprovider -p timeout -o timeout=120` — 17 passed, 164.00 с.
- После уточнения границы чтения SPEC Оператора: `python3 -m pytest tests/test_spec_budget.py -p no:cacheprovider -p timeout -o timeout=120` — 46 passed, 6.12 с.
- Итоговый штатный прогон: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X880B5T19K614APKS2EEA tests/test_spec_audit_gate.py` — 6 passed, итог пульта 16.44 с, код выхода pytest 0. Повтор подтвердил AC-1/AC-2 на окончательном дереве после уточнения operator_submit.
- `python3 scripts/codebase_map.py` выполнен; тесты, их помощники, перечни закрепления и защищённые файлы не изменены. Полный набор не запускался: он остаётся CI и гейту приёмки.
- `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X880B5T19K614APKS2EEA/PLAN.md` и `git diff --check` — успешно.
