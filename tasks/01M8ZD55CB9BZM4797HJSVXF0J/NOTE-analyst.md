# Записка analyst (шаг 3 — второй возврат с гейта SPEC, решения 1–3)

## Выяснено
- Опытом на базе (рабочая копия, d5052404): `inspect.getsource(amend._rule_plank_errors)` содержит и `size_marks`, и `sandbox_sources`; сигнатура `(task_id, files, rule, profile)`. Параметр `sandbox_sources` есть у шести функций (`amend._labelled_long_lived_errors`, `_long_lived_errors`, `_check_code_head_long_lived`, `_refuse_code_head_static`, `preflight._groups`, `_long_lived`), `size_marks` нет ни у одной из них. `amend._sandbox_sources` есть. Значит, каждое утверждение нового AC-2 на базе ложно.
- Фикстура `tmp_root` — `tests/fixtures.py:65`.

## Не сработало
- `cd … && …` в Bash требует одобрения — команды запускаю из рабочего каталога с абсолютными путями.

## Где остановился
- SPEC.md исправлен (status: ready, бюджет 70 без изменений), guard — «ок». Шаг закончен.
- Правки: AC-2 — утверждение по тексту `_rule_plank_errors` (getsource), у шести функций только `sandbox_sources`, утверждения «нет size_marks» сняты; вводный абзац «Критериев приёмки» — «без настоящего git и процессов; AC-1 берёт фикстуру tmp_root»; в «Материалах» — строка решений второго возврата. Решение 2 (seeded в test_ac7) SPEC не меняет — проверка на ревью.

## Чего не хватило
- Ничего существенного: факты решения 1 проверил одним вызовом python.
