# Записка test_author

## Выяснено
- Все три AC — долгоживущие, по SPEC в новом файле модуля `tests/test_doctor_suite_cost.py`
  (в зонах; в базе файла нет). Планки в acceptance_tests/ нет.
- Функции: test_ac1_goal_line_level_by_goal_and_rounding, test_ac1_goal_line_reads_goal_at_call_time,
  test_ac2_goal_line_text_prefix_share_and_tail, test_ac3_goal_line_wired_to_check_and_goal_alert_after_ack.
- На базе все 4 красны провалом `hasattr`. Временный стаб (goal_line + _goal_check в check_suite_cost
  между «CI:» и «локальный прогон:», ack-правило как `suite_duration._reference`, max ack, строго `>`)
  — 4 зелёных; мутации `>=` и `min(acks)` краснят AC-3. Стаб откатан, git status — только новый файл.
- Время — `monkeypatch.setattr(store, "now", ...)`; день 2026-01-15 (прошлое, age_text по реальным часам).
- Текст оповещения в тесте: «задание CI проекта A у цели длительности — строка «цель CI:» `suite-cost:A` в `doctor`»
  (по образцу `_alert_message`, обратные кавычки вокруг `suite-cost:A` и `doctor`).
- Проект C: задача «TASKC0LOCAL» без записи targets — строка «локальный прогон:» всё равно есть (2 строки).
- preflight: все проверки пройдены.

## Не сработало
- Bash с `;`/`&&`+`|` и `sed -i` — требует подтверждения; мутации делал через Edit.
- pytest по абсолютному пути сторож принимает за полный прогон — запускать из рабочего каталога с относительным путём.

## Где остановился
- Тесты написаны, стаб проверен и убран, preflight зелёный. Карта codebase-map не регенерировалась (правка вне tests/ откатилась бы) — регенерирует разработчик.

## Чего не хватило
- Ничего существенного.
