# Записка spec_auditor — 01M8W8RT0K7WCHN46FJC6WQEMT

## Выяснено
- Гейт: orchestrator/advance_gates/tests_writing.py:1293 `_criterion_findings`, :1016 `_green_list` (regex по всему телу раздела), :1480 повторы `#n` идут отдельной находкой REPEAT_FINDING мимо `_criterion_findings`.
- Песочница артели в tests/sandbox.py:1130-1138 — `test_profile`, не `components:` → у артели в тестах гейт вне границы (`in_outcome_bounds`, acceptance.py:448). AC-6 обязан переписать запись артели под `components:` (как targets.yaml:55-70).
- Основание решения в репозитории — docs/adr/0033-test-suite-rules.md:32, 152-158, 201 (А7в), не «черновик ADR-0035».
- Автогейт: fsm_autogate.py:326-331 пробный период, :393-419 полный набор; между ними — правило планки, manual/skip/ci.
- Правило вины: models.py:1099-1120 — новая причина даёт «не установлена» (подтверждено).

## Не сработало
- grep с `cd`/переменными в Bash отклоняется — нужны абсолютные пути одной командой.

## Где остановился
- SPEC-AUDIT.md написан, вердикт concerns.

## Чего не хватило
- Как песочница пишет запись артели (tests/sandbox.py::ARTEL_TEST_PROFILE) — искал дольше всего.
