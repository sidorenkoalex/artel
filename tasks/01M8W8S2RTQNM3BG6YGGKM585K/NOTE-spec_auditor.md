# Записка spec_auditor — 01M8W8S2RTQNM3BG6YGGKM585K (визит 2, SPEC sha 9849e1ac)

## Выяснено
- Прежняя причина fail (advance_runs.py:277, `random.Random(box.seed)`) снята ANSWER-2 ответ 1: литерал 20261203 в мандате и в SPEC треб. 8.
- Факты сверены: test_form.py:71-74 (условие), :34-53 (узел), acceptance.py:377-427 (_seed_repeats_escalate), :972-978 (вызов после _branch_criteria_refuses), test_lint.findings:241, top_level_functions:229; tests_writing.py:722 и preflight.py:199 передают базу в узел; fsm_merge_gate.py:211 и fsm_advance.py:885 зовут form_gate.
- Опыт: seed_repeats (6 тестов) с is_canary=1 — 6 passed на коде базы; advance_runs::test_ac5 (2 варианта) с is_canary=1 — 2 passed. Перенос на канарейку работает.
- places(): 16→15 мест у «артель», доли [i::8] все непусты.
- Обход правила: ссылка без вызова (`pick = random.choice`, затем `pick()`), `getattr(random, ...)`, `__import__` — правило (а)/(б) их не видит; concerns.
- budget_usd 60 > рамки ТЗ $50 — на гейт.
- Запущен пробный прогон 13 файлов-кандидатов (образцы с random в строках) с приближённым правилом, подменённым в test_form.form_findings (фон bdkejf2a7).

## Не сработало
- запись в /tmp требует подтверждения; pytest.main из python -c сторож роли отклоняет, пока sys.argv не содержит путь файла.

## Где остановился
- Пробный прогон: ~300 тестов зелёные под приближённым правилом, оборван пределом 1500 с на ~86 % (хвост не досчитан).
- SPEC-AUDIT.md сдан: status ready, verdict concerns, guard — ок. Отклонения: обход ссылкой без вызова/getattr; budget 60 > рамки $50; проба чужих образцов не досчитана.

## Чего не хватило
- Перечня тестов, ведущих задачу пульта через гейт формы с образцами tests/ в строках — искал эвристикой по тройным кавычкам.
